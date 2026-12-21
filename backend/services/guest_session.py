from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import GuestSession
from backend.repositories.guest_session import GuestSessionRepository
from backend.security.session_token import (
    generate_guest_token,
    hash_guest_token,
)
from config import settings


@dataclass(slots=True)
class GuestSessionResult:
    session: GuestSession
    raw_token: str
    is_new: bool


class GuestSessionService:
    def __init__(
        self,
        repository: type[GuestSessionRepository] = GuestSessionRepository,
    ) -> None:
        self.repository = repository

    async def find_valid_session(
        self,
        db: AsyncSession,
        raw_token: str,
    ) -> GuestSession | None:
        return await self.repository.get_valid_by_token_hash(
            db=db,
            token_hash=hash_guest_token(raw_token),
            now=datetime.now(timezone.utc),
        )

    async def initialize(
        self,
        db: AsyncSession,
        existing_token: str | None,
    ) -> GuestSessionResult:
        now = datetime.now(timezone.utc)

        if existing_token:
            existing_session = await self.find_valid_session(
                db=db,
                raw_token=existing_token,
            )

            if existing_session:
                existing_session = await self.repository.update_last_active(
                    db=db,
                    session=existing_session,
                    now=now,
                )

                return GuestSessionResult(
                    session=existing_session,
                    raw_token=existing_token,
                    is_new=False,
                )

        raw_token = generate_guest_token()

        new_session = await self.repository.create(
            db=db,
            token_hash=hash_guest_token(raw_token),
            expires_at=now + timedelta(days=settings.guest_session_days),
            now=now,
        )

        return GuestSessionResult(
            session=new_session,
            raw_token=raw_token,
            is_new=True,
        )

    async def revoke(
        self,
        db: AsyncSession,
        session: GuestSession,
    ) -> None:
        await self.repository.revoke(
            db=db,
            session=session,
            now=datetime.now(timezone.utc),
        )


guest_session_service = GuestSessionService()
