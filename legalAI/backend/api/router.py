from fastapi import APIRouter

from backend.api.routes.auth import router as auth_router
from backend.api.routes.analysis import router as analysis_router
from backend.api.routes.chatbot import router as chatbot_router
from backend.api.routes.compare import router as compare_router
from backend.api.routes.documents import router as documents_router
from backend.api.routes.flags import router as flags_router
from backend.api.routes.pages import router as pages_router

router = APIRouter()
router.include_router(pages_router)
router.include_router(auth_router)
router.include_router(chatbot_router)
router.include_router(compare_router)
router.include_router(analysis_router)
router.include_router(flags_router)
router.include_router(documents_router)
