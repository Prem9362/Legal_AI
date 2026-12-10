from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.api.dependencies import get_active_document_id, get_user_id
from backend.services import document_pipeline as pipeline

router = APIRouter()


class ClauseRequest(BaseModel):
    clause: str


@router.post("/api/summarize")
def summarize(
    user_id: str = Depends(get_user_id),
    document_id: str = Depends(get_active_document_id),
):
    try:
        summary = pipeline.summarize_document(user_id=user_id, document_id=document_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Summarization failed: {exc}")
    return {"summary": summary}


@router.post("/api/clause")
def find_clause(
    body: ClauseRequest,
    user_id: str = Depends(get_user_id),
    document_id: str = Depends(get_active_document_id),
):
    if not body.clause.strip():
        raise HTTPException(status_code=400, detail="Enter a clause name to search.")

    try:
        brief, chunks = pipeline.find_clause(
            body.clause,
            user_id=user_id,
            document_id=document_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Clause search failed: {exc}")

    return {"clause": body.clause, "brief": brief, "chunks": chunks}