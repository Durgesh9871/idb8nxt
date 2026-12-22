import asyncio

from sqlalchemy import select

from backend.database.model import Document
from backend.database.session import AsyncSessionLocal
from rag.retrieval.dense import dense_retriever


TEST_QUERY = "Does the company sell personal information " "to advertisers?"


async def main() -> None:
    async with AsyncSessionLocal() as db:
        document = await db.scalar(
            select(Document).where(
                Document.original_filename == "privacy_policy.txt",
                Document.processing_status == "INDEXED",
            )
        )

        if document is None:
            raise RuntimeError("Indexed privacy_policy.txt was not found.")

        results = await dense_retriever.retrieve(
            db=db,
            query=TEST_QUERY,
            document_id=document.id,
            top_k=5,
        )

        print(f"Query: {TEST_QUERY}")
        print(f"Document: {document.original_filename}")
        print(f"Retrieved: {len(results)} chunks")

        for result in results:
            print("\n-------------------------")
            print(f"Rank: {result.rank}")
            print(f"Score: {result.score:.4f}")
            print(f"Page: {result.page_number}")
            print(f"Section: {result.section_title}")
            print(f"Text: {result.content[:500]}")


if __name__ == "__main__":
    asyncio.run(main())
