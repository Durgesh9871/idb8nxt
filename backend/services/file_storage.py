import asyncio
import logging
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from urllib.parse import quote

import httpx
from fastapi import UploadFile

from config import settings


logger = logging.getLogger(__name__)


class UnsupportedDocumentTypeError(ValueError):
    pass


class DocumentTooLargeError(ValueError):
    pass


class InvalidDocumentContentError(ValueError):
    pass


class ObjectStorageError(RuntimeError):
    pass


@dataclass(slots=True)
class StoredUpload:
    path: Path
    storage_key: str
    original_filename: str
    size_bytes: int


class DocumentFileStorage:
    """Private Supabase object storage with bounded temporary upload staging."""

    allowed_extensions = {".pdf", ".txt"}

    def __init__(self) -> None:
        self.temp_root = Path(tempfile.gettempdir()) / "groundcheck-uploads"
        self.bucket = settings.supabase_storage_bucket
        self.base_url = settings.supabase_url.rstrip("/")
        self.service_key = settings.supabase_service_role_key.get_secret_value()
        self._bucket_ready = False
        self._bucket_lock = asyncio.Lock()

    async def save(self, upload: UploadFile, guest_session_id: uuid.UUID) -> StoredUpload:
        original_filename = Path(upload.filename or "").name.strip()
        if not original_filename or len(original_filename) > 255:
            raise UnsupportedDocumentTypeError("A valid filename is required.")
        extension = Path(original_filename).suffix.lower()
        if extension not in self.allowed_extensions:
            raise UnsupportedDocumentTypeError("Only PDF and TXT documents are supported.")

        await asyncio.to_thread(self.temp_root.mkdir, parents=True, exist_ok=True)
        temporary_path = self.temp_root / f"{uuid.uuid4()}{extension}"
        storage_key = f"guest-sessions/{guest_session_id}/{uuid.uuid4()}{extension}"

        await upload.seek(0)
        try:
            size = await asyncio.to_thread(
                self._copy_bounded,
                upload.file,
                temporary_path,
                settings.document_max_upload_bytes,
                settings.document_upload_chunk_bytes,
            )
            await asyncio.to_thread(self._validate_content, temporary_path, extension)
            await self._upload_object(
                path=temporary_path,
                storage_key=storage_key,
                content_type=(
                    "application/pdf" if extension == ".pdf" else "text/plain"
                ),
            )
        except Exception:
            await asyncio.to_thread(temporary_path.unlink, missing_ok=True)
            raise
        finally:
            await upload.close()

        return StoredUpload(
            path=temporary_path,
            storage_key=storage_key,
            original_filename=original_filename,
            size_bytes=size,
        )

    async def remove(self, storage_key: str) -> None:
        if not storage_key.startswith("guest-sessions/"):
            await self._remove_legacy_local_file(storage_key)
            return
        await self._ensure_bucket()
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(
                "DELETE",
                f"{self.base_url}/storage/v1/object/{quote(self.bucket, safe='')}",
                headers=self._headers(),
                json={"prefixes": [storage_key]},
            )
        if response.status_code not in {200, 204, 404}:
            raise ObjectStorageError(self._storage_error("delete", response))

    async def cleanup_temporary(self, path: Path) -> None:
        resolved = path.resolve()
        root = self.temp_root.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError("Refusing to remove a file outside temporary upload storage.")
        await asyncio.to_thread(resolved.unlink, missing_ok=True)

    async def _upload_object(
        self,
        *,
        path: Path,
        storage_key: str,
        content_type: str,
    ) -> None:
        await self._ensure_bucket()
        body = await asyncio.to_thread(path.read_bytes)
        object_path = quote(f"{self.bucket}/{storage_key}", safe="/")
        headers = {
            **self._headers(),
            "Content-Type": content_type,
            "x-upsert": "false",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/storage/v1/object/{object_path}",
                headers=headers,
                content=body,
            )
        if response.status_code not in {200, 201}:
            raise ObjectStorageError(self._storage_error("upload", response))

    async def _ensure_bucket(self) -> None:
        if self._bucket_ready:
            return
        async with self._bucket_lock:
            if self._bucket_ready:
                return
            bucket_id = quote(self.bucket, safe="")
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{self.base_url}/storage/v1/bucket/{bucket_id}",
                    headers=self._headers(),
                )
                if response.status_code == 404:
                    response = await client.post(
                        f"{self.base_url}/storage/v1/bucket",
                        headers=self._headers(),
                        json={
                            "id": self.bucket,
                            "name": self.bucket,
                            "public": False,
                            "file_size_limit": settings.document_max_upload_bytes,
                            "allowed_mime_types": ["application/pdf", "text/plain"],
                        },
                    )
                    if response.status_code not in {200, 201, 409}:
                        raise ObjectStorageError(self._storage_error("create bucket", response))
                elif response.status_code != 200:
                    raise ObjectStorageError(self._storage_error("read bucket", response))
            self._bucket_ready = True

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.service_key}",
            "apikey": self.service_key,
        }

    @staticmethod
    def _storage_error(operation: str, response: httpx.Response) -> str:
        detail = " ".join(response.text.split())[:500]
        return f"Supabase Storage {operation} failed ({response.status_code}): {detail}"

    @staticmethod
    async def _remove_legacy_local_file(storage_path: str) -> None:
        candidate = Path(storage_path).resolve()
        legacy_root = (Path.cwd() / "storage" / "documents").resolve()
        if candidate.is_relative_to(legacy_root):
            await asyncio.to_thread(candidate.unlink, missing_ok=True)
        else:
            logger.warning("Skipped cleanup for unrecognized legacy storage path: %s", storage_path)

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
