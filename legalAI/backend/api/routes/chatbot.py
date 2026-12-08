from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from backend.api.dependencies import get_user_id
from backend.api.pdf_upload import read_and_validate_pdf
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import list_uploaded_documents, save_pdf_to_postgres

router = APIRouter()


class AskRequest(BaseModel):
    question: str
    history: list[dict] = []


@router.post("/api/upload")
async def upload_pdf(request: Request, file: UploadFile = File(...), user_id: str = Depends(get_user_id)):
    pdf_bytes = await read_and_validate_pdf(file)

    try:
        chunks = pipeline.index_pdf(pdf_bytes, user_id=user_id, filename=file.filename)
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


@router.get("/api/current-document")
def current_document(request: Request, user_id: str = Depends(get_user_id)):
    indexed = pipeline.get_indexed_document_info(user_id)
    if not indexed:
        request.app.state.documents_by_user.pop(user_id, None)
        return {"has_document": False}

    saved_state = request.app.state.documents_by_user.get(user_id, {})
    filename = saved_state.get("filename") or indexed.get("filename")
    pdf_saved = saved_state.get("pdf_saved", False)
    saved_documents = None

    if not filename or not pdf_saved:
        try:
            saved_documents = list_uploaded_documents(user_id=user_id)
        except Exception as exc:
            if not filename:
                raise HTTPException(
                    status_code=500,
                    detail="Could not restore the saved document name.",
                ) from exc

    saved_rows = saved_documents.get("documents", []) if saved_documents else []
    if not filename and saved_rows:
        filename = saved_rows[0]["filename"]
    if filename and any(item["filename"] == filename for item in saved_rows):
        pdf_saved = True

    if not filename:
        return {"has_document": False}

    document = {
        "filename": filename,
        "chunks": indexed["chunks"],
        "pdf_saved": pdf_saved,
    }
    request.app.state.documents_by_user[user_id] = document
    return {"has_document": True, **document}

@router.post("/api/ask")
def ask(body: AskRequest, user_id: str = Depends(get_user_id)):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    try:
        answer, chunks = pipeline.answer_question(body.question, body.history, user_id=user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question answering failed: {exc}")
    return {"answer": answer, "chunks": chunks}
