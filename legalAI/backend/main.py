from fastapi import FastAPI

from backend.api.router import router as api_router

app = FastAPI(title="Legal AI Contract Chatbot")
app.include_router(api_router)
app.state.current_filename = None
app.state.current_pdf_saved = False
