from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import GuestSession
from backend.database.session import get_db
from backend.services.guest_session import guest_session_service
from config import settings


async def get_current_guest(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> GuestSession:
    raw_token = request.cookies.get(settings.guest_cookie_name)

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid guest session is required.",
        )

    session = await guest_session_service.find_valid_session(
        db=db,
        raw_token=raw_token,
    )

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Guest session is invalid, expired, or revoked.",
        )

    return session
