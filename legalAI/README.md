# Legal AI Assistant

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

Set `GROQ_API_KEY` in `backend/.env`. For chatbot answer and comparison extraction caching, start a Redis server and set `REDIS_URL` in `backend/.env` (local default: `redis://localhost:6379/0`). Redis is optional. If it is unavailable, comparison caching falls back to PostgreSQL and process memory; the chatbot still works but does not cache answers. To save original PDFs and use the Documents page, also set `DATABASE_URL` and make sure that PostgreSQL is running with the configured database created.

To email an issue review, configure Gmail MCP OAuth in `backend/.env`:

```env
GMAIL_MCP_OAUTH_CLIENT_ID=your-google-oauth-client-id.apps.googleusercontent.com
GMAIL_MCP_OAUTH_CLIENT_SECRET=your-google-oauth-client-secret
# Optional; this is the default Google Gmail MCP endpoint.
GMAIL_MCP_URL=https://gmailmcp.googleapis.com/mcp/v1
```

Create a Google Cloud project and OAuth client for an AI-powered agent, then put its client ID and (if provided) client secret in the environment file. Select the AI-powered agent option for the OAuth client. The first email attempt opens Google sign-in/consent; the Gmail account you authorize is the sender. The signed-in Legal AI account email is prefilled as the recipient, and you may edit it before pressing **Email report**. The **Email report** click is the approval for one send; the MCP client grants only `ALLOW_ONCE`, never a lasting approval. No SMTP host, app password, Node.js, or local email server is needed. Keep `backend/.env` private and never commit it.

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

ChromaDB stores searchable text chunks for chatbot RAG. PostgreSQL stores uploaded PDF bytes, issue review results, and a durable cache of extracted comparison sections. Redis is used as a 24-hour cache for repeated chatbot answers and comparison extractions when available. If Redis is unavailable, comparison caching falls back to PostgreSQL and process memory; chatbot answers are generated normally without caching. Chat questions include the last five user/assistant exchanges as follow-up context.

The project includes session-based login authentication. Set a stable SESSION_SECRET in backend/.env before running the app.


