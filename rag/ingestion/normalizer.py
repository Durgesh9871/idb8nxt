import re
import unicodedata

from langchain_core.documents import Document


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    text = text.replace("\u00a0", " ")

    # Collapse spaces within lines.
    text = re.sub(r"[ \t]+", " ", text)

    # Remove spaces surrounding line breaks.
    text = re.sub(r" *\n *", "\n", text)

    # Preserve paragraphs but remove excessive blank lines.
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def normalize_documents(
    documents: list[Document],
) -> list[Document]:
    normalized: list[Document] = []

    for document in documents:
        content = normalize_text(document.page_content)

        if not content:
            continue

        metadata = dict(document.metadata)

        # PyPDFLoader pages are normally zero-based.
        if "page" in metadata:
            metadata["page_number"] = int(metadata["page"]) + 1

        normalized.append(
            Document(
                page_content=content,
                metadata=metadata,
            )
        )

    if not normalized:
        raise ValueError("The document contains no usable text.")

    return normalized
