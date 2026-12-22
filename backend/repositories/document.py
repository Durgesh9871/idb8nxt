import uuid

from sqlalchemy import case, delete, func, or_, select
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

    @staticmethod
    async def find_by_id(db: AsyncSession, document_id: uuid.UUID) -> Document | None:
        return await db.get(Document, document_id)

    @staticmethod
    async def list_accessible(
        db: AsyncSession,
        guest_session_id: uuid.UUID,
    ) -> list[tuple[Document, int]]:
        from backend.database.model import DocumentChunk

        chunk_count = (
            select(func.count(DocumentChunk.id))
            .where(DocumentChunk.document_id == Document.id)
            .correlate(Document)
            .scalar_subquery()
        )
        rows = await db.execute(
            select(Document, chunk_count.label("chunk_count"))
            .where(
                or_(
                    Document.visibility == "SYSTEM",
                    Document.guest_session_id == guest_session_id,
                )
            )
            .order_by(
                case((Document.visibility == "SYSTEM", 0), else_=1),
                Document.created_at.desc(),
            )
        )
        return [(document, int(count)) for document, count in rows.all()]

    @staticmethod
    async def find_accessible_with_chunk_count(
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> tuple[Document, int] | None:
        from backend.database.model import DocumentChunk

        chunk_count = (
            select(func.count(DocumentChunk.id))
            .where(DocumentChunk.document_id == Document.id)
            .correlate(Document)
            .scalar_subquery()
        )
        row = (
            await db.execute(
                select(Document, chunk_count.label("chunk_count")).where(
                    Document.id == document_id,
                    or_(
                        Document.visibility == "SYSTEM",
                        Document.guest_session_id == guest_session_id,
                    ),
                )
            )
        ).one_or_none()
        if row is None:
            return None
        return row[0], int(row[1])

    @staticmethod
    async def find_owned_private(
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> Document | None:
        return await db.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.visibility == "PRIVATE",
                Document.guest_session_id == guest_session_id,
            )
        )

    @staticmethod
    async def delete_by_id(db: AsyncSession, document_id: uuid.UUID) -> None:
        await db.execute(delete(Document).where(Document.id == document_id))
