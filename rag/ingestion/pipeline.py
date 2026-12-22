from pathlib import Path

from rag.ingestion.chunker import PolicyChunker
from rag.ingestion.hashing import (
    calculate_file_checksum,
    calculate_text_checksum,
)
from rag.ingestion.loaders import load_document
from rag.ingestion.normalizer import normalize_documents
from rag.ingestion.types import PreparedDocument


class DocumentPreparationPipeline:
    def __init__(
        self,
        chunker: PolicyChunker | None = None,
    ) -> None:
        self.chunker = chunker or PolicyChunker()

    def prepare(
        self,
        file_path: Path,
    ) -> PreparedDocument:
        if not file_path.exists():
            raise FileNotFoundError(f"Document does not exist: {file_path}")

        file_checksum = calculate_file_checksum(file_path)

        loaded_documents = load_document(file_path)
        normalized_documents = normalize_documents(loaded_documents)

        complete_text = "\n\n".join(
            document.page_content for document in normalized_documents
        )

        text_checksum = calculate_text_checksum(complete_text)

        chunks = self.chunker.split(normalized_documents)

        for chunk in chunks:
            content_hash = calculate_text_checksum(chunk.page_content)

            chunk.metadata["content_hash"] = content_hash
            chunk.metadata["document_checksum"] = file_checksum
            chunk.metadata["document_text_checksum"] = text_checksum

        return PreparedDocument(
            file_path=file_path,
            file_checksum=file_checksum,
            text_checksum=text_checksum,
            page_count=len(normalized_documents),
            chunks=chunks,
        )


document_preparation_pipeline = DocumentPreparationPipeline()
