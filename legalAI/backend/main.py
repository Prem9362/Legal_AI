from fastapi import FastAPI

from backend.api.router import router as api_router

app = FastAPI(title="Legal AI Assistant")
app.include_router(api_router)
app.state.documents_by_user = {}


