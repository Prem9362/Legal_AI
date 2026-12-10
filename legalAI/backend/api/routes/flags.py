from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from backend.api.dependencies import get_active_document_id, get_user_id
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import save_contract_flags

router = APIRouter()


class FlagRequest(BaseModel):
    perspective: str


@router.post("/api/flags")
def flag_contract(
    body: FlagRequest,
    request: Request,
    user_id: str = Depends(get_user_id),
    document_id: str = Depends(get_active_document_id),
):
    if body.perspective.lower() not in ("client", "vendor"):
        raise HTTPException(status_code=400, detail="Choose Client or Vendor.")

    document = pipeline.get_indexed_document_info(user_id, document_id)
    if not document:
        raise HTTPException(status_code=400, detail="Please upload or select an indexed PDF first.")
    filename = document["filename"]

    try:
        results = pipeline.analyze_issues(
            body.perspective,
            user_id=user_id,
            document_id=document_id,
        )
        saved = save_contract_flags(filename, body.perspective, results, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Issue review failed: {exc}")
    return {
        **results,
        "filename": filename,
        "pdf_saved": document["pdf_saved"],
        "saved": saved,
    }