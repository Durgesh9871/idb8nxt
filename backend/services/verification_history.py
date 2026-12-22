import uuid
from collections import Counter
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from backend.repositories.verification import VerificationRepository
from backend.schema.verification import (
    VerificationHistoryItem,
    VerificationHistoryListResponse,
    VerificationHistoryDetailResponse,
    VerificationResponse,
    VerificationStatsResponse,
)


class VerificationNotFoundError(LookupError):
    pass


class VerificationHistoryService:
    async def list_history(
        self,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID,
        search: str | None,
        document_id: uuid.UUID | None,
        verdict: str | None,
        date_from: date | None,
        date_to: date | None,
        page: int,
        page_size: int,
    ) -> VerificationHistoryListResponse:
        rows, total = await VerificationRepository.list_owned(
            db,
            guest_session_id=guest_session_id,
            search=search,
            document_id=document_id,
            verdict=verdict,
            date_from=date_from,
            date_to=date_to,
            page=page,
            page_size=page_size,
        )
        return VerificationHistoryListResponse(
            items=[
                VerificationHistoryItem(
                    verification_id=row.id,
                    document_id=row.document_id,
                    document_title=row.document_title,
                    answer_preview=self._preview(row.answer_text),
                    overall_verdict=row.overall_verdict,
                    support_score=row.support_score,
                    total_claims=row.total_claims,
                    created_at=row.created_at,
                )
                for row in rows
            ],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_detail(
        self,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID,
        verification_id: uuid.UUID,
    ) -> VerificationHistoryDetailResponse:
        row = await VerificationRepository.get_owned(
            db,
            verification_id=verification_id,
            guest_session_id=guest_session_id,
        )
        if row is None:
            raise VerificationNotFoundError("Verification run was not found.")
        result = VerificationResponse.model_validate(row.result_payload)
        return VerificationHistoryDetailResponse(
            **result.model_dump(),
            document_title=row.document_title,
            answer_text=row.answer_text,
        )

    async def stats(
        self,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID,
    ) -> VerificationStatsResponse:
        rows = await VerificationRepository.list_stats_rows(db, guest_session_id)
        distribution = Counter(verdict for verdict, _, _ in rows)
        total_claims = sum(total for _, total, _ in rows)
        supported_claims = sum(int(counts.get("SUPPORTED", 0)) for _, _, counts in rows)
        supported_percentage = (
            round((supported_claims / total_claims) * 100, 2) if total_claims else 0.0
        )
        return VerificationStatsResponse(
            total_runs=len(rows),
            total_claims=total_claims,
            supported_claims=supported_claims,
            supported_claim_percentage=supported_percentage,
            needs_review_runs=distribution["NEEDS_REVIEW"],
            verdict_distribution=dict(distribution),
        )

    @staticmethod
    def _preview(answer: str, limit: int = 240) -> str:
        normalized = " ".join(answer.split())
        return normalized if len(normalized) <= limit else f"{normalized[: limit - 1]}…"


verification_history_service = VerificationHistoryService()
