from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.guest_session import get_current_guest
from backend.database.model import GuestSession
from backend.database.session import get_db
from backend.schema.guest_session import GuestSessionResponse
from backend.services.guest_session import guest_session_service
from config import settings


router = APIRouter(
    prefix="/guest-sessions",
    tags=["Guest sessions"],
)


@router.post("", response_model=GuestSessionResponse)
async def create_or_restore_guest_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> GuestSessionResponse:
    existing_token = request.cookies.get(settings.guest_cookie_name)

    result = await guest_session_service.initialize(
        db=db,
        existing_token=existing_token,
    )

    response.set_cookie(
        key=settings.guest_cookie_name,
        value=result.raw_token,
        max_age=settings.guest_session_days * 24 * 60 * 60,
        expires=result.session.expires_at,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )

    return GuestSessionResponse(
        id=result.session.id,
        created_at=result.session.created_at,
        last_active_at=result.session.last_active_at,
        expires_at=result.session.expires_at,
        is_new=result.is_new,
    )


@router.get("/current", response_model=GuestSessionResponse)
async def read_current_guest_session(
    session: GuestSession = Depends(get_current_guest),
) -> GuestSessionResponse:
    return GuestSessionResponse(
        id=session.id,
        created_at=session.created_at,
        last_active_at=session.last_active_at,
        expires_at=session.expires_at,
        is_new=False,
    )


@router.delete(
    "/current",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def revoke_current_guest_session(
    session: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await guest_session_service.revoke(
        db=db,
        session=session,
    )

    response = Response(status_code=status.HTTP_204_NO_CONTENT)

    response.delete_cookie(
        key=settings.guest_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite=settings.cookie_samesite,
    )

    return response
