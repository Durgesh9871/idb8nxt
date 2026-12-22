import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import DocumentChunk
from sqlalchemy import select

class DocumentChunkRepository:
    @staticmethod
    async def add_many(
        db: AsyncSession,
        chunks: list[DocumentChunk],
    ) -> None:
        db.add_all(chunks)
        await db.flush()

    @staticmethod
    async def list_by_document(
        db: AsyncSession,
        document_id: uuid.UUID,
    ) -> list[DocumentChunk]:
        statement = (
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )

        result = await db.scalars(statement)
        return list(result.all())

    @staticmethod
    async def delete_by_document(
        db: AsyncSession,
        document_id: uuid.UUID,
    ) -> None:
        await db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        )

    @staticmethod   
    async def list_for_indexing(
        db: AsyncSession,
        document_id: uuid.UUID,
        ) -> list[DocumentChunk]:
        statement = (
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.vector_status.in_(
                ["PENDING", "FAILED"]
            ),
        )
        .order_by(DocumentChunk.chunk_index)
        )
        result = await db.scalars(statement)
        return list(result.all())

    @staticmethod
    async def mark_indexed(
        db: AsyncSession,
        chunks: list[DocumentChunk],
        ) -> None:
        for chunk in chunks:
            chunk.vector_status = "INDEXED"

        await db.flush()

    @staticmethod
    async def mark_failed(
        db: AsyncSession,
        chunks: list[DocumentChunk],
        ) -> None:
        for chunk in chunks:
            chunk.vector_status = "FAILED"

        await db.flush()

    @staticmethod
    async def get_by_ids(
        db: AsyncSession,
        chunk_ids: list[uuid.UUID],
    ) -> list[DocumentChunk]:
        if not chunk_ids:
            return []

        statement = select(DocumentChunk).where(DocumentChunk.id.in_(chunk_ids))

        result = await db.scalars(statement)
        return list(result.all())
