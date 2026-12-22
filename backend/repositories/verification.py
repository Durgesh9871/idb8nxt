import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import VerificationRun
from backend.schema.verification import VerificationResponse


class VerificationRepository:
    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID,
        document_title: str,
        answer_text: str,
        response: VerificationResponse,
    ) -> VerificationRun:
        run = VerificationRun(
            id=response.verification_id,
            guest_session_id=guest_session_id,
            document_id=response.document_id,
            document_title=document_title,
            answer_text=answer_text,
            overall_verdict=response.overall_verdict,
            support_score=response.support_score,
            total_claims=response.total_claims,
            verdict_counts=response.verdict_counts,
            result_payload=response.model_dump(mode="json"),
            created_at=response.created_at,
        )
        db.add(run)
        try:
            await db.commit()
        except Exception:
            await db.rollback()
            raise
        return run

    @staticmethod
    async def get_owned(
        db: AsyncSession,
        *,
        verification_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> VerificationRun | None:
        return await db.scalar(
            select(VerificationRun).where(
                VerificationRun.id == verification_id,
                VerificationRun.guest_session_id == guest_session_id,
            )
        )

    @classmethod
    async def list_owned(
        cls,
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
    ) -> tuple[list[VerificationRun], int]:
        conditions = [VerificationRun.guest_session_id == guest_session_id]
        if search:
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    VerificationRun.answer_text.ilike(pattern),
                    VerificationRun.document_title.ilike(pattern),
                    cast(VerificationRun.id, String).ilike(pattern),
                )
            )
        if document_id:
            conditions.append(VerificationRun.document_id == document_id)
        if verdict:
            conditions.append(VerificationRun.overall_verdict == verdict)
        if date_from:
            conditions.append(
                VerificationRun.created_at
                >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
            )
        if date_to:
            conditions.append(
                VerificationRun.created_at
                < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
            )

        total = int(
            await db.scalar(
                select(func.count(VerificationRun.id)).where(*conditions)
            )
            or 0
        )
        rows = await db.scalars(
            select(VerificationRun)
            .where(*conditions)
            .order_by(VerificationRun.created_at.desc(), VerificationRun.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(rows), total

    @staticmethod
    async def list_stats_rows(
        db: AsyncSession,
        guest_session_id: uuid.UUID,
    ) -> list[tuple[str, int, dict]]:
        rows = await db.execute(
            select(
                VerificationRun.overall_verdict,
                VerificationRun.total_claims,
                VerificationRun.verdict_counts,
            ).where(VerificationRun.guest_session_id == guest_session_id)
        )
        return [(verdict, int(total), counts or {}) for verdict, total, counts in rows.all()]
