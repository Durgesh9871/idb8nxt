from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document


@dataclass(slots=True)
class PreparedDocument:
    file_path: Path
    file_checksum: str
    text_checksum: str
    page_count: int
    chunks: list[Document]
