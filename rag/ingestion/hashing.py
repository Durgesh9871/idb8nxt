import hashlib
from pathlib import Path


def calculate_file_checksum(
    file_path: Path,
    block_size: int = 1024 * 1024,
) -> str:
    digest = hashlib.sha256()

    with file_path.open("rb") as file:
        while block := file.read(block_size):
            digest.update(block)

    return digest.hexdigest()


def calculate_text_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
