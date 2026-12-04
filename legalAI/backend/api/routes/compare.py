from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.api.pdf_upload import read_and_validate_pdf
from backend.services import document_pipeline as pipeline

router = APIRouter()


@router.post("/api/compare")
async def compare_documents(file_a: UploadFile = File(...), file_b: UploadFile = File(...)):
    pdf_a = await read_and_validate_pdf(file_a)
    pdf_b = await read_and_validate_pdf(file_b)
    try:
        return await run_in_threadpool(
            pipeline.compare_documents, pdf_a, pdf_b, file_a.filename, file_b.filename
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Document comparison failed: {exc}")
