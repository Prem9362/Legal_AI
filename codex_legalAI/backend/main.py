from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import save_pdf_to_postgres

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"
HTML_DIR = FRONTEND_DIR / "html"
CSS_DIR = FRONTEND_DIR / "css"
JS_DIR = FRONTEND_DIR / "js"
app = FastAPI(title="Legal AI Contract Chatbot")


class AskRequest(BaseModel):
    question: str
    history: list[dict] = []


@app.get("/")
def home():
    return FileResponse(HTML_DIR / "index.html")


@app.get("/css/{filename}")
def css_file(filename: str):
    return FileResponse(CSS_DIR / filename)


@app.get("/js/{filename}")
def js_file(filename: str):
    return FileResponse(JS_DIR / filename)


@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        chunks = pipeline.index_pdf(pdf_bytes)
        postgres_saved = save_pdf_to_postgres(file.filename, pdf_bytes)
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


@app.post("/api/ask")
def ask(body: AskRequest):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    try:
        answer, chunks = pipeline.answer_question(body.question, body.history)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question answering failed: {exc}")
    return {"answer": answer, "chunks": chunks}
