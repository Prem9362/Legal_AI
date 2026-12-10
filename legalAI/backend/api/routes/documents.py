from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from backend.api.dependencies import get_user_id
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import delete_uploaded_document, get_uploaded_pdf, list_uploaded_documents

router = APIRouter()

@router.get("/api/documents")
def list_documents(user_id: str = Depends(get_user_id)):
    try:
        result = list_uploaded_documents(user_id=user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load documents: {exc}")
    if result is None:
        return {"configured": False, "count": 0, "documents": []}
    return {"configured": True, **result}



@router.delete("/api/documents/{record_id}")
def delete_document(
    record_id: int,
    request: Request,
    user_id: str = Depends(get_user_id),
):
    try:
        deleted = delete_uploaded_document(record_id, user_id=user_id)
        if deleted is None:
            raise HTTPException(status_code=404, detail="Document not found.")

        document_id = deleted["document_id"]
        if document_id:
            pipeline.delete_indexed_document(user_id, document_id)
        elif deleted["last_same_filename"]:
            pipeline.delete_indexed_documents_by_filename(user_id, deleted["filename"])

        if (
            request.session.get("active_document_id") == document_id
            or (
                not document_id
                and deleted["last_same_filename"]
                and request.session.get("active_document_filename") == deleted["filename"]
            )
        ):
            request.session.pop("active_document_id", None)
            request.session.pop("active_document_filename", None)
            request.session.pop("active_pdf_saved", None)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not delete document: {exc}")

    return {"message": "Document deleted.", "filename": deleted["filename"]}


@router.get("/api/document-file")
def document_file(filename: str, user_id: str = Depends(get_user_id)):
    try:
        pdf_bytes = get_uploaded_pdf(filename, user_id=user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load the PDF: {exc}")
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="The original PDF was not saved in PostgreSQL.")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@router.get("/api/document-highlight")
def document_highlight(filename: str, page: int, quote: str, user_id: str = Depends(get_user_id)):
    if page < 1:
        raise HTTPException(status_code=400, detail="Page numbers start at 1.")

    try:
        pdf_bytes = get_uploaded_pdf(filename, user_id=user_id)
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


