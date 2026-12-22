import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.guest_session import get_current_guest
from backend.database.model import GuestSession
from backend.database.session import get_db
from backend.schema.verification import (
    VerificationHistoryListResponse,
    VerificationHistoryDetailResponse,
    VerificationRequest,
    VerificationResponse,
    VerificationStatsResponse,
)
from backend.services.answer_verification import (
    DocumentNotAccessibleError,
    DocumentNotReadyError,
    answer_verification_service,
)
from backend.services.verification_history import (
    VerificationNotFoundError,
    verification_history_service,
)


router = APIRouter(prefix="/verifications", tags=["Answer verification"])


@router.get("", response_model=VerificationHistoryListResponse)
async def list_verifications(
    search: str | None = Query(default=None, max_length=200),
    document_id: uuid.UUID | None = None,
    verdict: str | None = Query(default=None, pattern="^(SUPPORTED|PARTIALLY_SUPPORTED|NEEDS_REVIEW|NO_CLAIMS)$"),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> VerificationHistoryListResponse:
    return await verification_history_service.list_history(
        db,
        guest_session_id=guest.id,
        search=search,
        document_id=document_id,
        verdict=verdict,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=VerificationStatsResponse)
async def verification_stats(
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> VerificationStatsResponse:
    return await verification_history_service.stats(db, guest_session_id=guest.id)


@router.get("/{verification_id}", response_model=VerificationHistoryDetailResponse)
async def get_verification(
    verification_id: uuid.UUID,
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> VerificationHistoryDetailResponse:
    try:
        return await verification_history_service.get_detail(
            db,
            guest_session_id=guest.id,
            verification_id=verification_id,
        )
    except VerificationNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.post("", response_model=VerificationResponse)
async def verify_answer(
    payload: VerificationRequest,
    guest: GuestSession = Depends(get_current_guest),
    db: AsyncSession = Depends(get_db),
) -> VerificationResponse:
    try:
        return await answer_verification_service.verify(
            db,
            guest_session_id=guest.id,
            document_id=payload.document_id,
            answer_text=payload.answer_text,
        )
    except DocumentNotAccessibleError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except DocumentNotReadyError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
