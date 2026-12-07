from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from backend.api.dependencies import get_user_id
from backend.api.pdf_upload import read_and_validate_pdf
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import save_pdf_to_postgres

router = APIRouter()


class AskRequest(BaseModel):
    question: str
    history: list[dict] = []


@router.post("/api/upload")
async def upload_pdf(request: Request, file: UploadFile = File(...), user_id: str = Depends(get_user_id)):
    pdf_bytes = await read_and_validate_pdf(file)

    try:
        chunks = pipeline.index_pdf(pdf_bytes, user_id=user_id)
        postgres_saved = save_pdf_to_postgres(file.filename, pdf_bytes, user_id=user_id)
        request.app.state.documents_by_user[user_id] = {
            "filename": file.filename,
            "pdf_saved": postgres_saved,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "message": "PDF indexed successfully",
        "filename": file.filename,
        "chunks": chunks,
        "postgres_saved": postgres_saved,
        "postgres_message": "Saved to PostgreSQL." if postgres_saved else "PostgreSQL not configured; PDF indexed in ChromaDB only."
    }


@router.post("/api/ask")
def ask(body: AskRequest, user_id: str = Depends(get_user_id)):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    try:
        answer, chunks = pipeline.answer_question(body.question, body.history, user_id=user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question answering failed: {exc}")
    return {"answer": answer, "chunks": chunks}
