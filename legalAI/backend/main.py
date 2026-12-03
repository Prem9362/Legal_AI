from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import get_uploaded_pdf, save_contract_flags, save_pdf_to_postgres

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"
HTML_DIR = FRONTEND_DIR / "html"
CSS_DIR = FRONTEND_DIR / "css"
JS_DIR = FRONTEND_DIR / "js"
app = FastAPI(title="Legal AI Contract Chatbot")
app.state.current_filename = None
app.state.current_pdf_saved = False

MAX_PDF_SIZE_BYTES = 20 * 1000 * 1000
MAX_PDF_SIZE_MB = 20
MAX_PDF_PAGES = 100


class AskRequest(BaseModel):
    question: str
    history: list[dict] = []


class ClauseRequest(BaseModel):
    clause: str


class FlagRequest(BaseModel):
    perspective: str


async def read_and_validate_pdf(upload: UploadFile):
    filename = upload.filename or "Uploaded PDF"
    if not upload.filename or not upload.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail=f"{filename} must be a PDF file.")

    pdf_bytes = await upload.read(MAX_PDF_SIZE_BYTES + 1)
    if len(pdf_bytes) > MAX_PDF_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"{filename} is larger than {MAX_PDF_SIZE_MB} MB. Choose a smaller PDF.",
        )
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail=f"{filename} is empty.")

    try:
        page_count = pipeline.get_pdf_page_count(pdf_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if page_count > MAX_PDF_PAGES:
        raise HTTPException(
            status_code=413,
            detail=f"{filename} has {page_count} pages. The limit is {MAX_PDF_PAGES} pages per PDF.",
        )
    return pdf_bytes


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
    pdf_bytes = await read_and_validate_pdf(file)

    try:
        chunks = pipeline.index_pdf(pdf_bytes)
        postgres_saved = save_pdf_to_postgres(file.filename, pdf_bytes)
        app.state.current_filename = file.filename
        app.state.current_pdf_saved = postgres_saved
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


@app.post("/api/compare")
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


@app.post("/api/ask")
def ask(body: AskRequest):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    try:
        answer, chunks = pipeline.answer_question(body.question, body.history)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question answering failed: {exc}")
    return {"answer": answer, "chunks": chunks}

@app.get("/summary")
def summary_page():
    return FileResponse(HTML_DIR / "summary.html")


@app.get("/clauses")
def clauses_page():
    return FileResponse(HTML_DIR / "clauses.html")


@app.get("/compare")
def compare_page():
    return FileResponse(HTML_DIR / "compare.html")


@app.post("/api/summarize")
def summarize():
    try:
        summary = pipeline.summarize_document()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Summarization failed: {exc}")
    return {"summary": summary}

@app.post("/api/clause")
def find_clause(body: ClauseRequest):
    if not body.clause.strip():
        raise HTTPException(status_code=400, detail="Enter a clause name to search.")

    try:
        brief, chunks = pipeline.find_clause(body.clause)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Clause search failed: {exc}")

    return {"clause": body.clause, "brief": brief, "chunks": chunks}

@app.get("/flags")
def flags_page():
    return FileResponse(HTML_DIR / "flags.html")


@app.post("/api/flags")
def flag_contract(body: FlagRequest):
    if body.perspective.lower() not in ("client", "vendor"):
        raise HTTPException(status_code=400, detail="Choose Client or Vendor.")
    filename = app.state.current_filename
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
        "pdf_saved": app.state.current_pdf_saved,
        "saved": saved,
    }


@app.get("/api/document-file")
def document_file(filename: str):
    try:
        pdf_bytes = get_uploaded_pdf(filename)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load the PDF: {exc}")
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="The original PDF was not saved in PostgreSQL.")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )

@app.get("/api/document-highlight")
def document_highlight(filename: str, page: int, quote: str):
    if page < 1:
        raise HTTPException(status_code=400, detail="Page numbers start at 1.")

    try:
        pdf_bytes = get_uploaded_pdf(filename)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load the PDF: {exc}")
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="The original PDF was not saved in PostgreSQL.")

    try:
        import fitz
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="PDF highlighting needs PyMuPDF. Install the backend requirements and restart the server.",
        ) from exc

    try:
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
        if page > len(document):
            raise HTTPException(status_code=404, detail="The requested page does not exist.")

        pdf_page = document[page - 1]
        words = quote.split()
        candidates = [
            quote,
            " ".join(words),
            " ".join(words[:30]),
            " ".join(words[:12]),
        ]
        highlighted = False
        ocr_textpage = None
        for candidate in dict.fromkeys(value for value in candidates if value):
            matches = pdf_page.search_for(candidate, quads=True)
            if not matches:
                try:
                    if ocr_textpage is None:
                        ocr_textpage = pdf_page.get_textpage_ocr(
                            language=pipeline.TESSERACT_LANG,
                            dpi=300,
                            full=True,
                            tessdata=pipeline.TESSDATA_DIR,
                        )
                    matches = pdf_page.search_for(
                        candidate,
                        quads=True,
                        textpage=ocr_textpage,
                    )
                except Exception as exc:
                    raise HTTPException(
                        status_code=503,
                        detail="Tesseract OCR is needed to highlight scanned PDF text. "
                        "Install it on the server and make sure its language data is available.",
                    ) from exc
            if matches:
                pdf_page.add_highlight_annot(matches)
                highlighted = True
                break

        if not highlighted:
            raise HTTPException(
                status_code=422,
                detail="The evidence text could not be located on that page.",
            )

        highlighted_pdf = document.tobytes(garbage=4, deflate=True)
        document.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not highlight the source text: {exc}")

    return Response(
        content=highlighted_pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )
