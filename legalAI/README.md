# Legal AI Contract Assistant

A FastAPI application for uploading contract PDFs, asking questions with RAG, summarizing contracts, finding clauses, flagging possible issues, and comparing document versions.

## Project structure

```text
backend/
  api/
    router.py                 # Registers the page and API routers
    pdf_upload.py              # Shared PDF validation and upload limits
    routes/
      pages.py                 # HTML and static asset routes
      chatbot.py               # PDF upload and chatbot question APIs
      compare.py               # Document comparison API
      analysis.py              # Summary and clause search APIs
      flags.py                 # Issue flagging API
      documents.py             # Saved PDF viewing, highlights, and document list API
  services/
    document_pipeline.py       # PDF extraction, OCR, chunking, retrieval, and LLM calls
  storage/
    postgres.py                # PostgreSQL persistence
  database/chroma_db/          # Persistent ChromaDB storage
frontend/
  pages/                       # HTML page per feature
  assets/
    css/style.css              # Shared styles
    js/                        # Page behavior
```

## Run locally

From the project root, activate your Python environment and install dependencies:

```bat
python -m pip install -r backend/requirements.txt
```

Set `GROQ_API_KEY` in `backend/.env`. To save original PDFs and use the Documents page, also set `DATABASE_URL` and make sure that PostgreSQL is running with the configured database created.

Start the server:

```bat
uvicorn backend.main:app --reload
```

Then open `http://127.0.0.1:8000`.

## Pages

- `/` — upload a PDF and chat about it
- `/dashboard` — document count and recent uploads saved in PostgreSQL
- `/documents` — saved PDF list
- `/summary` — contract summary
- `/clauses` — clause search
- `/compare` — compare two PDF versions
- `/flags` — review potential contract issues

## PDF processing

PDF uploads are limited to 20 MB and 100 pages. The pipeline extracts selectable PDF text and uses Tesseract OCR for scanned pages. Set `TESSERACT_LANG` to choose another installed language. If PyMuPDF cannot locate Tesseract language data, set `TESSDATA_PREFIX` in `backend/.env` to the `tessdata` folder.

ChromaDB stores searchable text chunks for RAG. PostgreSQL stores uploaded PDF bytes and issue review results when configured. Chat questions include the last five user/assistant exchanges as follow-up context.

The project does not yet include login authentication.
