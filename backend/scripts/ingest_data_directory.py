import asyncio
from pathlib import Path

from backend.database.session import AsyncSessionLocal
from backend.services.document_ingestion import (
    document_ingestion_service,
)
from rag.ingestion.loaders import SUPPORTED_EXTENSIONS


DATA_DIRECTORY = Path("rag/Data")


async def main() -> None:
    document_paths = sorted(
        path
        for path in DATA_DIRECTORY.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    if not document_paths:
        print("No supported documents found.")
        return

    async with AsyncSessionLocal() as db:
        for document_path in document_paths:
            result = await document_ingestion_service.ingest(
                db=db,
                file_path=document_path,
                guest_session_id=None,
                visibility="SYSTEM",
                source_type="SEED",
            )

            print(f"\nDocument: {document_path.name}")
            print(f"ID: {result.document_id}")
            print(f"Duplicate: {result.is_duplicate}")
            print(f"Reason: {result.duplicate_reason}")
            print(f"Chunks: {result.chunk_count}")
            print(f"Status: {result.processing_status}")


if __name__ == "__main__":
    asyncio.run(main())
