from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.services import document_pipeline as pipeline
from backend.storage.postgres import save_contract_flags

router = APIRouter()


class FlagRequest(BaseModel):
    perspective: str


@router.post("/api/flags")
def flag_contract(body: FlagRequest, request: Request):
    if body.perspective.lower() not in ("client", "vendor"):
        raise HTTPException(status_code=400, detail="Choose Client or Vendor.")
    filename = request.app.state.current_filename
    if not filename:
        raise HTTPException(status_code=400, detail="Please upload a PDF first.")
    try:
        results = pipeline.analyze_issues(body.perspective)
        saved = save_contract_flags(filename, body.perspective, results)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Issue review failed: {exc}")
    return {
        **results,
        "filename": filename,
        "pdf_saved": request.app.state.current_pdf_saved,
        "saved": saved,
    }
