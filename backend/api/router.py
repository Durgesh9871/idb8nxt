from fastapi import APIRouter

from backend.api.routes.guest_sessions import router as guest_sessions_router


api_router = APIRouter(prefix="/api/v1")

api_router.include_router(guest_sessions_router)
