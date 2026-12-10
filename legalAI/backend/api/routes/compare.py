import asyncio
import hashlib
from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.api.dependencies import get_user_id
from backend.api.pdf_upload import read_and_validate_pdf
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import (
    get_comparison_sections_cache,
    save_comparison_sections_cache,
)
from backend.storage.redis_cache import get_json_cache, set_json_cache

router = APIRouter()

_CACHE_LIMIT = 24
_MEMORY_CACHE = OrderedDict()
_MEMORY_CACHE_LOCK = Lock()


def _comparison_content_hash(pdf_bytes: bytes) -> str:
    versioned_content = b"comparison-sections-v1:" + pdf_bytes
    return hashlib.sha256(versioned_content).hexdigest()


def _redis_cache_key(user_id: str, content_hash: str) -> str:
    user_key = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:24]
    return f"comparison:sections:v1:{user_key}:{content_hash}"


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


@router.post("/api/compare")
async def compare_documents(
    file_a: UploadFile = File(...),
    file_b: UploadFile = File(...),
    user_id: str = Depends(get_user_id),
):
    pdf_a = await read_and_validate_pdf(file_a)
    pdf_b = await read_and_validate_pdf(file_b)
    try:
        if pdf_a == pdf_b:
            sections_a = await run_in_threadpool(_get_or_extract_sections, user_id, pdf_a)
            sections_b = sections_a
        else:
            sections_a, sections_b = await asyncio.gather(
                run_in_threadpool(_get_or_extract_sections, user_id, pdf_a),
                run_in_threadpool(_get_or_extract_sections, user_id, pdf_b),
            )
        return await run_in_threadpool(
            pipeline.compare_extracted_sections,
            sections_a,
            sections_b,
            file_a.filename,
            file_b.filename,
        )
    except pipeline.GroqRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Document comparison failed: {exc}")