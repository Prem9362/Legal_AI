import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

from backend.api.middleware import LoginRequiredMiddleware
from backend.api.router import router as api_router

app = FastAPI(title="Legal AI Assistant")

# Add the login guard first. SessionMiddleware must wrap it so the guard can read the session cookie.
app.add_middleware(LoginRequiredMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET") or secrets.token_urlsafe(32),
    session_cookie="legal_ai_session",
    max_age=12 * 60 * 60,
    same_site="lax",
    https_only=os.getenv("COOKIE_SECURE", "false").lower() == "true",
)
app.include_router(api_router)
app.state.documents_by_user = {}