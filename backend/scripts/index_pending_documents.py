import asyncio

from sqlalchemy import select

from backend.database.model import Document
from backend.database.session import AsyncSessionLocal
from backend.services.vector_indexing import (
    vector_indexing_service,
)


async def main() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.scalars(
            select(Document)
            .where(Document.processing_status.in_(["EMBEDDING", "FAILED"]))
            .order_by(Document.created_at)
        )

        documents = list(result.all())

        if not documents:
            print("No documents are waiting for indexing.")
            return

        for document in documents:
            print(f"Indexing: {document.original_filename}")

            count = await vector_indexing_service.index_document(
                db,
                document,
            )

            print(f"Indexed {count} chunks for " f"{document.original_filename}")


if __name__ == "__main__":
    asyncio.run(main())
