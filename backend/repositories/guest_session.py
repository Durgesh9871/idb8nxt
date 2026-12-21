from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import GuestSession


class GuestSessionRepository:
    @staticmethod
    async def get_valid_by_token_hash(
        db: AsyncSession,
        token_hash: str,
        now: datetime,
    ) -> GuestSession | None:
        statement = select(GuestSession).where(
            GuestSession.token_hash == token_hash,
            GuestSession.revoked_at.is_(None),
            GuestSession.expires_at > now,
        )

        return await db.scalar(statement)

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        token_hash: str,
        expires_at: datetime,
        now: datetime,
    ) -> GuestSession:
        session = GuestSession(
            token_hash=token_hash,
            created_at=now,
            last_active_at=now,
            expires_at=expires_at,
        )

        db.add(session)
        await db.commit()
        await db.refresh(session)

        return session

    @staticmethod
    async def update_last_active(
        db: AsyncSession,
        session: GuestSession,
        now: datetime,
    ) -> GuestSession:
        session.last_active_at = now

        await db.commit()
        await db.refresh(session)

        return session

    @staticmethod
    async def revoke(
        db: AsyncSession,
        session: GuestSession,
        now: datetime,
    ) -> None:
        session.revoked_at = now
        await db.commit()
