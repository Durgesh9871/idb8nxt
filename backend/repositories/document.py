import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import Document


class DocumentRepository:
    @staticmethod
    def _owner_condition(guest_session_id: uuid.UUID | None):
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
        return await db.scalar(
            select(Document).where(
                cls._owner_condition(guest_session_id),
                Document.checksum == checksum,
            )
        )

    @classmethod
    async def find_by_text_checksum(
        cls,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID | None,
        text_checksum: str,
    ) -> Document | None:
        return await db.scalar(
            select(Document).where(
                cls._owner_condition(guest_session_id),
                Document.text_checksum == text_checksum,
            )
        )

    @staticmethod
    async def add(db: AsyncSession, document: Document) -> Document:
        db.add(document)
        await db.flush()
        return document

    @staticmethod
    async def find_accessible_by_id(
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> Document | None:
        return await db.scalar(
            select(Document).where(
                Document.id == document_id,
                or_(
                    Document.visibility == "SYSTEM",
                    Document.guest_session_id == guest_session_id,
                ),
            )
        )

    @staticmethod
    async def find_system_by_filename(
        db: AsyncSession,
        filename: str,
    ) -> Document | None:
        return await db.scalar(
            select(Document).where(
                Document.visibility == "SYSTEM",
                Document.original_filename == filename,
            )
        )
