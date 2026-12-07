from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

BACKEND_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"
PAGES_DIR = FRONTEND_DIR / "pages"
CSS_DIR = FRONTEND_DIR / "assets" / "css"
JS_DIR = FRONTEND_DIR / "assets" / "js"

router = APIRouter()


@router.get("/login")
def login_page():
    return FileResponse(PAGES_DIR / "login" / "index.html")


@router.get("/register")
def register_page():
    return FileResponse(PAGES_DIR / "register" / "index.html")

@router.get("/")
def home():
    return FileResponse(PAGES_DIR / "dashboard" / "index.html")


@router.get("/upload")
def upload_page():
    return FileResponse(PAGES_DIR / "upload" / "index.html")


@router.get("/css/{filename}")
def css_file(filename: str):
    return FileResponse(CSS_DIR / filename)


@router.get("/js/{filename}")
def js_file(filename: str):
    return FileResponse(JS_DIR / filename)


@router.get("/dashboard")
def dashboard_page():
    return FileResponse(PAGES_DIR / "dashboard" / "index.html")


@router.get("/documents")
def documents_page():
    return FileResponse(PAGES_DIR / "documents" / "index.html")

@router.get("/summary")
def summary_page():
    return FileResponse(PAGES_DIR / "summary" / "index.html")


@router.get("/clauses")
def clauses_page():
    return FileResponse(PAGES_DIR / "clause-library" / "index.html")


@router.get("/compare")
def compare_page():
    return FileResponse(PAGES_DIR / "compare-versions" / "index.html")


@router.get("/flags")
def flags_page():
    return FileResponse(PAGES_DIR / "issue-flags" / "index.html")





