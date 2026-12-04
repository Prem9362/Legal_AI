from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

BACKEND_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"
HTML_DIR = FRONTEND_DIR / "pages"
CSS_DIR = FRONTEND_DIR / "assets" / "css"
JS_DIR = FRONTEND_DIR / "assets" / "js"

router = APIRouter()


@router.get("/")
def home():
    return FileResponse(HTML_DIR / "index.html")


@router.get("/css/{filename}")
def css_file(filename: str):
    return FileResponse(CSS_DIR / filename)


@router.get("/js/{filename}")
def js_file(filename: str):
    return FileResponse(JS_DIR / filename)


@router.get("/summary")
def summary_page():
    return FileResponse(HTML_DIR / "summary.html")


@router.get("/clauses")
def clauses_page():
    return FileResponse(HTML_DIR / "clauses.html")


@router.get("/compare")
def compare_page():
    return FileResponse(HTML_DIR / "compare.html")


@router.get("/flags")
def flags_page():
    return FileResponse(HTML_DIR / "flags.html")

