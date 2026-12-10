from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from backend.api.dependencies import get_active_document_id, get_user_id
from backend.api.pdf_upload import read_and_validate_pdf
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import list_uploaded_documents, save_pdf_to_postgres

router = APIRouter()


class AskRequest(BaseModel):
    question: str
    history: list[dict] = []


class SelectDocumentRequest(BaseModel):
    document_id: str



def _restore_pdf_saved_status(user_id: str, indexed: dict):
    """Recover saved-file status for the legacy Chroma collection."""
    if indexed.get("pdf_saved") or not indexed.get("filename"):
        return indexed
    try:
        stored = list_uploaded_documents(user_id=user_id)
        if stored and any(
            item["filename"] == indexed["filename"]
            for item in stored.get("documents", [])
        ):
            indexed["pdf_saved"] = True
            pipeline.mark_document_pdf_saved(
                user_id,
                indexed["document_id"],
                True,
            )
    except Exception:
        pass
    return indexed

@router.post("/api/upload")
async def upload_pdf(request: Request, file: UploadFile = File(...), user_id: str = Depends(get_user_id)):
    pdf_bytes = await read_and_validate_pdf(file)
    document_id = uuid4().hex

    try:
        chunks = pipeline.index_pdf(
            pdf_bytes,
            user_id=user_id,
            filename=file.filename,
            document_id=document_id,
        )
        postgres_saved = save_pdf_to_postgres(
            file.filename,
            pdf_bytes,
            user_id=user_id,
            document_id=document_id,
        )
        pipeline.mark_document_pdf_saved(user_id, document_id, postgres_saved)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    request.session["active_document_id"] = document_id
    request.session["active_document_filename"] = file.filename
    request.session["active_pdf_saved"] = postgres_saved

    return {
        "message": "PDF indexed successfully",
        "document_id": document_id,
        "filename": file.filename,
        "chunks": chunks,
        "postgres_saved": postgres_saved,
        "postgres_message": "Saved to PostgreSQL." if postgres_saved else "PostgreSQL not configured; PDF indexed in ChromaDB only."
    }


@router.get("/api/indexed-documents")
def indexed_documents(user_id: str = Depends(get_user_id)):
    try:
        documents = pipeline.list_indexed_documents(user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load indexed documents: {exc}")
    return {"documents": documents}


@router.get("/api/current-document")
def current_document(request: Request, user_id: str = Depends(get_user_id)):
    try:
        documents = pipeline.list_indexed_documents(user_id)
        selected_id = request.session.get("active_document_id")
        indexed = pipeline.get_indexed_document_info(user_id, selected_id) if selected_id else None

        if not indexed and documents:
            indexed = documents[0]
            selected_id = indexed["document_id"]

        if not indexed:
            request.session.pop("active_document_id", None)
            request.session.pop("active_document_filename", None)
            request.session.pop("active_pdf_saved", None)
            return {"has_document": False}

        indexed = _restore_pdf_saved_status(user_id, indexed)
        request.session["active_document_id"] = selected_id
        request.session["active_document_filename"] = indexed["filename"]
        request.session["active_pdf_saved"] = indexed["pdf_saved"]
        return {"has_document": True, **indexed}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not restore the selected document: {exc}")


@router.post("/api/select-document")
def select_document(
    body: SelectDocumentRequest,
    request: Request,
    user_id: str = Depends(get_user_id),
):
    try:
        indexed = pipeline.get_indexed_document_info(user_id, body.document_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not indexed:
        raise HTTPException(status_code=404, detail="That indexed document could not be found.")

    indexed = _restore_pdf_saved_status(user_id, indexed)
    request.session["active_document_id"] = indexed["document_id"]
    request.session["active_document_filename"] = indexed["filename"]
    request.session["active_pdf_saved"] = indexed["pdf_saved"]
    return {"message": "Selected indexed document.", **indexed}


@router.post("/api/ask")
def ask(
    body: AskRequest,
    user_id: str = Depends(get_user_id),
    document_id: str = Depends(get_active_document_id),
):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    try:
        answer, chunks = pipeline.answer_question(
            body.question,
            body.history,
            user_id=user_id,
            document_id=document_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question answering failed: {exc}")
    return {"answer": answer, "chunks": chunks}