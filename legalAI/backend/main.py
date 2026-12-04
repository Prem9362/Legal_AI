
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import get_uploaded_pdf
from backend.api.routes.pages import router as pages_router
from backend.api.routes.chatbot import router as chatbot_router
from backend.api.routes.compare import router as compare_router
from backend.api.routes.analysis import router as analysis_router
from backend.api.routes.flags import router as flags_router

app = FastAPI(title="Legal AI Contract Chatbot")
app.include_router(pages_router)
app.include_router(chatbot_router)
app.include_router(compare_router)
app.include_router(analysis_router)
app.include_router(flags_router)
app.state.current_filename = None
app.state.current_pdf_saved = False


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






