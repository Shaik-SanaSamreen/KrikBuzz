from fastapi import APIRouter

from app.api.ai import router as ai_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.matches import router as matches_router
from app.api.predictions import router as predictions_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(matches_router, prefix="/matches", tags=["matches"])
api_router.include_router(predictions_router, prefix="/matches", tags=["predictions"])
api_router.include_router(chat_router, prefix="/matches", tags=["chat"])
api_router.include_router(ai_router, prefix="/matches", tags=["ai"])
