import asyncio

from sqlalchemy import select, update

from backend.database.model import Document, DocumentChunk
from backend.database.session import AsyncSessionLocal
from backend.services.vector_indexing import vector_indexing_service


async def main() -> None:
    async with AsyncSessionLocal() as db:
        documents = list(
            (
                await db.scalars(
                    select(Document).where(Document.processing_status == "INDEXED")
                )
            ).all()
        )
        if not documents:
            print("No indexed documents require reindexing.")
            return

        for document in documents:
            await db.execute(
                update(DocumentChunk)
                .where(DocumentChunk.document_id == document.id)
                .values(vector_status="PENDING")
            )
            document.processing_status = "EMBEDDING"
        await db.commit()

        for document in documents:
            count = await vector_indexing_service.index_document(db, document)
            print(f"Reindexed {count} chunks for {document.original_filename}")


if __name__ == "__main__":
    asyncio.run(main())
