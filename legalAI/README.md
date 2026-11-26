# Legal AI Assistant - Contract Chat (Functionality 1)

Simple project structure:
- `frontend/`: HTML, CSS, JavaScript
- `backend/main.py`: FastAPI routes and frontend file serving
- `backend/services/document_pipeline.py`: PDF extraction, chunking, ChromaDB retrieval, Groq response, and chat context
- `backend/storage/postgres.py`: PostgreSQL storage for original PDF files
- `backend/database/chroma_db/`: persistent ChromaDB files

## Setup
1. Create/activate your Python environment.
2. From the project root install: `python -m pip install -r backend/requirements.txt`
3. Copy `backend/.env.example` to `backend/.env`, then set your Groq API key and PostgreSQL URL.
4. Ensure PostgreSQL is running and the database named `legal_ai` exists (create it once in PostgreSQL).
5. Start from the project root: `uvicorn backend.main:app --reload`
6. Open http://127.0.0.1:8000

## OCR for scanned PDFs
Scanned pages are sent through PyMuPDF's integrated Tesseract OCR when normal PDF text extraction returns no text. Install Tesseract language data on the computer or server that runs FastAPI. English is the default; set `TESSERACT_LANG` to another installed language code if needed. If PyMuPDF cannot locate the language data, set `TESSDATA_PREFIX` in `backend/.env` to the full path of the Tesseract `tessdata` folder. The same OCR text is used to locate evidence for highlighting scanned PDF pages.

PostgreSQL stores uploaded PDF file bytes and filename. ChromaDB stores extracted chunks for RAG. Chat context sends the last 5 exchanges (10 messages) with the question. If PostgreSQL isn't configured, PDF indexing still works and the upload response tells you it wasn't saved in PostgreSQL.
