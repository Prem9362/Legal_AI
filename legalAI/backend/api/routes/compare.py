import asyncio
import hashlib
import json
from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from backend.api.dependencies import get_user_id
from backend.api.pdf_upload import read_and_validate_pdf
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import (
    get_comparison_sections_cache,
    get_uploaded_pdf_by_id,
    save_comparison_sections_cache,
)
from backend.storage.redis_cache import get_json_cache, set_json_cache

router = APIRouter()


class SavedCompareRequest(BaseModel):
    document_a_id: int
    document_b_id: int

_CACHE_LIMIT = 24
_MEMORY_CACHE = OrderedDict()
_MEMORY_CACHE_LOCK = Lock()
_COMPARISON_RESULT_CACHE = OrderedDict()
_COMPARISON_RESULT_CACHE_LIMIT = 24


def _comparison_content_hash(pdf_bytes: bytes) -> str:
    versioned_content = b"comparison-sections-v1:" + pdf_bytes
    return hashlib.sha256(versioned_content).hexdigest()


def _redis_cache_key(user_id: str, content_hash: str) -> str:
    user_key = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:24]
    return f"comparison:sections:v1:{user_key}:{content_hash}"


def _comparison_result_cache_key(user_id, pdf_a, pdf_b, name_a, name_b):
    """Build an ordered, user-specific key for a completed PDF comparison."""
    payload = json.dumps(
        {
            "user_id": str(user_id),
            "hash_a": _comparison_content_hash(pdf_a),
            "hash_b": _comparison_content_hash(pdf_b),
            "name_a": name_a or "Version A.pdf",
            "name_b": name_b or "Version B.pdf",
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"comparison:result:v1:{digest}"


def _remember_comparison_result(cache_key, result):
    with _MEMORY_CACHE_LOCK:
        _COMPARISON_RESULT_CACHE[cache_key] = result
        _COMPARISON_RESULT_CACHE.move_to_end(cache_key)
        while len(_COMPARISON_RESULT_CACHE) > _COMPARISON_RESULT_CACHE_LIMIT:
            _COMPARISON_RESULT_CACHE.popitem(last=False)


def _get_cached_comparison_result(cache_key):
    with _MEMORY_CACHE_LOCK:
        cached = _COMPARISON_RESULT_CACHE.get(cache_key)
        if cached is not None:
            _COMPARISON_RESULT_CACHE.move_to_end(cache_key)
            return cached

    cached = get_json_cache(cache_key)
    if (
        isinstance(cached, dict)
        and isinstance(cached.get("comparisons"), list)
        and isinstance(cached.get("only_in_a"), list)
        and isinstance(cached.get("only_in_b"), list)
    ):
        _remember_comparison_result(cache_key, cached)
        return cached
    return None


def _cache_comparison_result(cache_key, result):
    _remember_comparison_result(cache_key, result)
    set_json_cache(cache_key, result)


def _remember_sections(cache_key, sections):
    with _MEMORY_CACHE_LOCK:
        _MEMORY_CACHE[cache_key] = sections
        _MEMORY_CACHE.move_to_end(cache_key)
        while len(_MEMORY_CACHE) > _CACHE_LIMIT:
            _MEMORY_CACHE.popitem(last=False)


def _get_or_extract_sections(user_id: str, pdf_bytes: bytes):
    content_hash = _comparison_content_hash(pdf_bytes)
    memory_key = (str(user_id), content_hash)
    with _MEMORY_CACHE_LOCK:
        cached = _MEMORY_CACHE.get(memory_key)
        if cached is not None:
            _MEMORY_CACHE.move_to_end(memory_key)
            return cached

    redis_key = _redis_cache_key(user_id, content_hash)
    cached = get_json_cache(redis_key)
    if isinstance(cached, list):
        _remember_sections(memory_key, cached)
        return cached

    try:
        cached = get_comparison_sections_cache(user_id, content_hash)
    except Exception:
        cached = None
    if isinstance(cached, list):
        _remember_sections(memory_key, cached)
        set_json_cache(redis_key, cached)
        return cached

    sections = pipeline.extract_comparison_sections(pdf_bytes)
    try:
        save_comparison_sections_cache(user_id, content_hash, sections)
    except Exception:
        pass
    set_json_cache(redis_key, sections)
    _remember_sections(memory_key, sections)
    return sections


async def _compare_pdf_bytes(user_id: str, pdf_a: bytes, pdf_b: bytes, name_a: str, name_b: str):
    try:
        result_cache_key = _comparison_result_cache_key(
            user_id, pdf_a, pdf_b, name_a, name_b
        )
        cached_result = _get_cached_comparison_result(result_cache_key)
        if cached_result is not None:
            return cached_result

        if pdf_a == pdf_b:
            sections_a = await run_in_threadpool(_get_or_extract_sections, user_id, pdf_a)
            sections_b = sections_a
        else:
            sections_a, sections_b = await asyncio.gather(
                run_in_threadpool(_get_or_extract_sections, user_id, pdf_a),
                run_in_threadpool(_get_or_extract_sections, user_id, pdf_b),
            )
        result = await run_in_threadpool(
            pipeline.compare_extracted_sections,
            sections_a,
            sections_b,
            name_a,
            name_b,
        )
        _cache_comparison_result(result_cache_key, result)
        return result
    except pipeline.GroqRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Document comparison failed: {exc}")


@router.post("/api/compare")
async def compare_documents(
    file_a: UploadFile = File(...),
    file_b: UploadFile = File(...),
    user_id: str = Depends(get_user_id),
):
    pdf_a = await read_and_validate_pdf(file_a)
    pdf_b = await read_and_validate_pdf(file_b)
    return await _compare_pdf_bytes(user_id, pdf_a, pdf_b, file_a.filename, file_b.filename)


@router.post("/api/compare-saved")
async def compare_saved_documents(
    body: SavedCompareRequest,
    user_id: str = Depends(get_user_id),
):
    if body.document_a_id == body.document_b_id:
        raise HTTPException(status_code=400, detail="Choose two different saved contracts.")

    try:
        saved_a = await run_in_threadpool(get_uploaded_pdf_by_id, body.document_a_id, user_id)
        saved_b = await run_in_threadpool(get_uploaded_pdf_by_id, body.document_b_id, user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load the selected contracts: {exc}")

    if not saved_a or not saved_b:
        raise HTTPException(status_code=404, detail="One or both selected contracts were not found in your saved documents.")

    pdf_a, name_a = saved_a
    pdf_b, name_b = saved_b
    return await _compare_pdf_bytes(user_id, pdf_a, pdf_b, name_a, name_b)


@router.post("/api/compare-selection")
async def compare_selected_sources(
    document_a_id: int | None = Form(default=None),
    document_b_id: int | None = Form(default=None),
    file_a: UploadFile | None = File(default=None),
    file_b: UploadFile | None = File(default=None),
    user_id: str = Depends(get_user_id),
):
    """Compare saved PDFs and new uploads in any combination."""
    if (document_a_id is None) == (file_a is None):
        raise HTTPException(status_code=400, detail="For Version A, choose one saved contract or upload one PDF.")
    if (document_b_id is None) == (file_b is None):
        raise HTTPException(status_code=400, detail="For Version B, choose one saved contract or upload one PDF.")
    if document_a_id is not None and document_a_id == document_b_id:
        raise HTTPException(status_code=400, detail="Choose two different saved contracts.")

    async def resolve_source(document_id, upload, version):
        if document_id is not None:
            try:
                saved = await run_in_threadpool(get_uploaded_pdf_by_id, document_id, user_id)
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Could not load saved Version {version}: {exc}") from exc
            if not saved:
                raise HTTPException(status_code=404, detail=f"Saved Version {version} was not found in your documents.")
            return saved
        pdf_bytes = await read_and_validate_pdf(upload)
        return pdf_bytes, upload.filename or f"Version {version}.pdf"

    (pdf_a, name_a), (pdf_b, name_b) = await asyncio.gather(
        resolve_source(document_a_id, file_a, "A"),
        resolve_source(document_b_id, file_b, "B"),
    )
    return await _compare_pdf_bytes(user_id, pdf_a, pdf_b, name_a, name_b)
