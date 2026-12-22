from pathlib import Path

import pytest

from rag.ingestion.loaders import SUPPORTED_EXTENSIONS
from rag.ingestion.pipeline import DocumentPreparationPipeline


DATA_DIR = Path(__file__).resolve().parent.parent / "Data"


def get_documents_from_directory(directory: Path) -> list[Path]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Directory does not exist: {directory}")

    return sorted(
        file_path
        for file_path in directory.iterdir()
        if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


DOCUMENT_PATHS = get_documents_from_directory(DATA_DIR)


def test_data_directory_has_supported_files() -> None:
    assert DOCUMENT_PATHS, (
        f"No supported documents ({', '.join(sorted(SUPPORTED_EXTENSIONS))}) "
        f"found in {DATA_DIR}"
    )


def _print_result(result) -> None:
    print(f"\n=== {result.file_path.name} ===")
    print(f"file_path: {result.file_path}")
    print(f"file_checksum: {result.file_checksum}")
    print(f"text_checksum: {result.text_checksum}")
    print(f"page_count: {result.page_count}")
    print(f"chunk_count: {len(result.chunks)}")
    if result.chunks:
        first_chunk = result.chunks[0]
        print(f"first_chunk_metadata: {first_chunk.metadata}")
        print(f"first_chunk_preview: {first_chunk.page_content[:200]!r}")


@pytest.mark.parametrize(
    "file_path",
    DOCUMENT_PATHS,
    ids=lambda path: path.name,
)
def test_document_is_prepared(file_path: Path) -> None:
    pipeline = DocumentPreparationPipeline()

    result = pipeline.prepare(file_path)
    _print_result(result)

    assert result.file_checksum
    assert len(result.file_checksum) == 64

    assert result.text_checksum
    assert len(result.text_checksum) == 64

    assert result.page_count >= 1
    assert len(result.chunks) >= 1


@pytest.mark.parametrize(
    "file_path",
    DOCUMENT_PATHS,
    ids=lambda path: path.name,
)
def test_chunks_contain_required_metadata(file_path: Path) -> None:
    pipeline = DocumentPreparationPipeline()

    result = pipeline.prepare(file_path)

    first_chunk = result.chunks[0]

    assert first_chunk.page_content
    assert first_chunk.metadata["chunk_index"] == 0
    assert first_chunk.metadata["content_hash"]
    assert first_chunk.metadata["document_checksum"]
    assert first_chunk.metadata["document_text_checksum"]


@pytest.mark.parametrize(
    "file_path",
    DOCUMENT_PATHS,
    ids=lambda path: path.name,
)
def test_same_file_produces_same_checksums(file_path: Path) -> None:
    pipeline = DocumentPreparationPipeline()

    first = pipeline.prepare(file_path)
    second = pipeline.prepare(file_path)

    assert first.file_checksum == second.file_checksum
    assert first.text_checksum == second.text_checksum

    assert (
        first.chunks[0].metadata["content_hash"]
        == second.chunks[0].metadata["content_hash"]
    )


if __name__ == "__main__":
    pipeline = DocumentPreparationPipeline()
    print(f"Found {len(DOCUMENT_PATHS)} supported file(s) in {DATA_DIR}:")
    for path in DOCUMENT_PATHS:
        print(f"  - {path.name}")

    for file_path in DOCUMENT_PATHS:
        try:
            result = pipeline.prepare(file_path)
            _print_result(result)
        except Exception as exc:
            print(f"\n=== {file_path.name} (ERROR) ===")
            print(f"{type(exc).__name__}: {exc}")
