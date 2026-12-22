from pathlib import Path

from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
)
from langchain_core.documents import Document


SUPPORTED_EXTENSIONS = {".pdf", ".txt"}


def load_document(file_path: Path) -> list[Document]:
    extension = file_path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported document type: {extension}. "
            "Only PDF and TXT files are supported."
        )

    if extension == ".pdf":
        loader = PyPDFLoader(str(file_path))
    else:
        loader = TextLoader(
            str(file_path),
            encoding="utf-8",
            autodetect_encoding=True,
        )

    documents = loader.load()

    if not documents:
        raise ValueError("The document produced no readable content.")

    for document in documents:
        document.metadata["source_filename"] = file_path.name
        document.metadata["file_type"] = extension.lstrip(".")

    return documents
