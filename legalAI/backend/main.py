
from fastapi import FastAPI, HTTPException
from backend.services import document_pipeline as pipeline
from backend.api.routes.pages import router as pages_router
from backend.api.routes.chatbot import router as chatbot_router
from backend.api.routes.compare import router as compare_router
from backend.api.routes.analysis import router as analysis_router
from backend.api.routes.flags import router as flags_router
from backend.api.routes.documents import router as documents_router

app = FastAPI(title="Legal AI Contract Chatbot")
app.include_router(pages_router)
app.include_router(chatbot_router)
app.include_router(compare_router)
app.include_router(analysis_router)
app.include_router(flags_router)
app.include_router(documents_router)
app.state.current_filename = None
app.state.current_pdf_saved = False



