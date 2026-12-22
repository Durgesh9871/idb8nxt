import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.guest_session import get_current_guest
from backend.database.model import GuestSession
from backend.database.session import get_db
from backend.schema.document import (
    DocumentListResponse,
    DocumentResponse,
    DocumentRetryResponse,
    DocumentUploadResponse,
)
from backend.services.document_management import (
    DocumentBusyError,
    DocumentNotFoundError,
    DocumentRetryNotAllowedError,
    document_management_service,
)
from backend.services.document_processing import document_processing_service
from backend.services.file_storage import (
    DocumentTooLargeError,
    InvalidDocumentContentError,
    ObjectStorageError,
    UnsupportedDocumentTypeError,
)


router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> DocumentListResponse:
    items = await document_management_service.list_documents(db, guest.id)
    return DocumentListResponse(items=items, total=len(items))


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    try:
        return await document_management_service.get_document(
            db,
            document_id=document_id,
            guest_session_id=guest.id,
        )
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.post("", response_model=DocumentUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    response: Response,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    try:
        payload, result = await document_management_service.upload_document(
            db,
            upload=file,
            guest_session_id=guest.id,
        )
    except DocumentTooLargeError as error:
        raise HTTPException(status_code=413, detail=str(error)) from error
    except UnsupportedDocumentTypeError as error:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(error),
        ) from error
    except InvalidDocumentContentError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except ObjectStorageError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Document storage is temporarily unavailable.",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    if result.is_duplicate:
        response.status_code = status.HTTP_200_OK
    else:
        background_tasks.add_task(
            document_processing_service.index_document,
            result.document_id,
        )
    return payload


@router.post(
    "/{document_id}/retry",
    response_model=DocumentRetryResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> DocumentRetryResponse:
    try:
        document = await document_management_service.prepare_retry(
            db,
            document_id=document_id,
            guest_session_id=guest.id,
        )
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except DocumentRetryNotAllowedError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error

    background_tasks.add_task(document_processing_service.index_document, document.id)
    return DocumentRetryResponse(
        document_id=document.id,
        processing_status=document.processing_status,
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_document(
    document_id: uuid.UUID,
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> Response:
    try:
        await document_management_service.delete_document(
            db,
            document_id=document_id,
            guest_session_id=guest.id,
        )
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except DocumentBusyError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
