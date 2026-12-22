import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import Document


class DocumentRepository:
    @staticmethod
    def _owner_condition(
        guest_session_id: uuid.UUID | None,
    ):
        if guest_session_id is None:
            return Document.guest_session_id.is_(None)

        return Document.guest_session_id == guest_session_id

    @classmethod
    async def find_by_file_checksum(
        cls,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID | None,
        checksum: str,
    ) -> Document | None:
        statement = select(Document).where(
            cls._owner_condition(guest_session_id),
            Document.checksum == checksum,
        )

        return await db.scalar(statement)

    @classmethod
    async def find_by_text_checksum(
        cls,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID | None,
        text_checksum: str,
    ) -> Document | None:
        statement = select(Document).where(
            cls._owner_condition(guest_session_id),
            Document.text_checksum == text_checksum,
        )

        return await db.scalar(statement)

    @staticmethod
    async def add(
        db: AsyncSession,
        document: Document,
    ) -> Document:
        db.add(document)
        await db.flush()
        return document
