import asyncio
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from fastapi import UploadFile

from config import settings


class UnsupportedDocumentTypeError(ValueError):
    pass


class DocumentTooLargeError(ValueError):
    pass


class InvalidDocumentContentError(ValueError):
    pass


@dataclass(slots=True)
class StoredUpload:
    path: Path
    original_filename: str
    size_bytes: int


class DocumentFileStorage:
    allowed_extensions = {".pdf", ".txt"}

    def __init__(self) -> None:
        self.root = Path(settings.document_storage_dir).resolve()

    async def save(self, upload: UploadFile, guest_session_id: uuid.UUID) -> StoredUpload:
        original_filename = Path(upload.filename or "").name.strip()
        if not original_filename or len(original_filename) > 255:
            raise UnsupportedDocumentTypeError("A valid filename is required.")
        extension = Path(original_filename).suffix.lower()
        if extension not in self.allowed_extensions:
            raise UnsupportedDocumentTypeError("Only PDF and TXT documents are supported.")

        target_directory = self.root / str(guest_session_id)
        await asyncio.to_thread(target_directory.mkdir, parents=True, exist_ok=True)
        target = target_directory / f"{uuid.uuid4()}{extension}"

        await upload.seek(0)
        try:
            size = await asyncio.to_thread(
                self._copy_bounded,
                upload.file,
                target,
                settings.document_max_upload_bytes,
                settings.document_upload_chunk_bytes,
            )
            await asyncio.to_thread(self._validate_content, target, extension)
        except Exception:
            await asyncio.to_thread(target.unlink, missing_ok=True)
            raise
        finally:
            await upload.close()

        return StoredUpload(
            path=target,
            original_filename=original_filename,
            size_bytes=size,
        )

    async def remove(self, path: Path) -> None:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root):
            raise ValueError("Refusing to remove a file outside document storage.")
        await asyncio.to_thread(resolved.unlink, missing_ok=True)

    @staticmethod
    def _copy_bounded(
        source: BinaryIO,
        target: Path,
        max_bytes: int,
        chunk_bytes: int,
    ) -> int:
        size = 0
        with target.open("xb") as destination:
            while chunk := source.read(chunk_bytes):
                size += len(chunk)
                if size > max_bytes:
                    raise DocumentTooLargeError(
                        f"Document exceeds the {max_bytes // (1024 * 1024)} MB limit."
                    )
                destination.write(chunk)
        if size == 0:
            raise InvalidDocumentContentError("The uploaded document is empty.")
        return size

    @staticmethod
    def _validate_content(path: Path, extension: str) -> None:
        if extension == ".pdf":
            with path.open("rb") as file:
                if file.read(5) != b"%PDF-":
                    raise InvalidDocumentContentError("The uploaded file is not a valid PDF.")
            return
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            raise InvalidDocumentContentError("TXT documents must use UTF-8 encoding.") from error
        if "\x00" in content:
            raise InvalidDocumentContentError("The TXT document contains binary content.")


document_file_storage = DocumentFileStorage()
