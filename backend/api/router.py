from fastapi import APIRouter

from backend.api.routes.documents import router as documents_router
from backend.api.routes.guest_sessions import router as guest_sessions_router
from backend.api.routes.verifications import router as verifications_router


api_router = APIRouter(prefix="/api/v1")
api_router.include_router(guest_sessions_router)
api_router.include_router(documents_router)
api_router.include_router(verifications_router)
