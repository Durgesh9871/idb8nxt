from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.guest_session import get_current_guest
from backend.database.model import GuestSession
from backend.database.session import get_db
from backend.schema.verification import VerificationRequest, VerificationResponse
from backend.services.answer_verification import (
    DocumentNotAccessibleError,
    DocumentNotReadyError,
    answer_verification_service,
)


router = APIRouter(prefix="/verifications", tags=["Answer verification"])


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
