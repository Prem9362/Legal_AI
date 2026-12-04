from fastapi import HTTPException, UploadFile

from backend.services import document_pipeline as pipeline

MAX_PDF_SIZE_BYTES = 20 * 1000 * 1000
MAX_PDF_SIZE_MB = 20
MAX_PDF_PAGES = 100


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
