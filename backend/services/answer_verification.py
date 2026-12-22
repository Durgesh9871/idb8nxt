import asyncio
import uuid
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.session import AsyncSessionLocal
from backend.repositories.document import DocumentRepository
from backend.repositories.verification import VerificationRepository
from backend.schema.verification import (
    ClaimVerificationResponse,
    EvidenceResponse,
    VerificationResponse,
)
from config import settings
from rag.guardrails.evidence import bounded_evidence
from rag.guardrails.input import validate_answer
from rag.retrieval.pipeline import retrieval_pipeline
from rag.verification.claim_extractor import claim_extractor
from rag.verification.types import ExtractedClaim
from rag.verification.verifier import evidence_verifier


class DocumentNotAccessibleError(LookupError):
    pass


class DocumentNotReadyError(RuntimeError):
    pass


class AnswerVerificationService:
    async def verify(
        self,
        db: AsyncSession,
        *,
        guest_session_id: uuid.UUID,
        document_id: uuid.UUID,
        answer_text: str,
    ) -> VerificationResponse:
        clean_answer = validate_answer(answer_text)
        document = await DocumentRepository.find_accessible_by_id(
            db,
            document_id=document_id,
            guest_session_id=guest_session_id,
        )
        if document is None:
            raise DocumentNotAccessibleError("Document was not found or is not accessible.")
        if document.processing_status != "INDEXED":
            raise DocumentNotReadyError(
                f"Document is not ready for verification: {document.processing_status}."
            )

        claims = await claim_extractor.extract(clean_answer)
        semaphore = asyncio.Semaphore(settings.verification_concurrency)

        async def run(index: int, claim: ExtractedClaim) -> ClaimVerificationResponse:
            async with semaphore:
                return await self._verify_claim(
                    index,
                    claim,
                    document_id,
                    source_answer=clean_answer,
                )

        results = await asyncio.gather(
            *(run(index, claim) for index, claim in enumerate(claims))
        )
        response = self._build_response(document_id, results)
        await VerificationRepository.create(
            db,
            guest_session_id=guest_session_id,
            document_title=document.name,
            answer_text=clean_answer,
            response=response,
        )
        return response

    @staticmethod
    async def _verify_claim(
        index: int,
        claim: ExtractedClaim,
        document_id: uuid.UUID,
        *,
        source_answer: str,
    ) -> ClaimVerificationResponse:
        # Every concurrent claim owns its own SQLAlchemy session.
        async with AsyncSessionLocal() as claim_db:
            candidates = await retrieval_pipeline.retrieve(
                claim_db,
                query=claim.text,
                document_id=document_id,
                candidate_top_k=settings.verification_candidate_top_k,
                final_top_k=settings.verification_evidence_top_k,
            )
        evidence = bounded_evidence(
            candidates,
            max_characters=settings.max_evidence_characters,
        )
        verified = await evidence_verifier.verify(
            claim=claim.text,
            source_answer=source_answer,
            evidence=evidence,
        )
        return ClaimVerificationResponse(
            claim_index=index,
            claim_text=claim.text,
            start_offset=claim.start_offset,
            end_offset=claim.end_offset,
            verdict=verified.judgement.verdict,
            explanation=verified.judgement.explanation,
            confidence=verified.judgement.confidence,
            evidence=[
                EvidenceResponse(
                    chunk_id=item.chunk_id,
                    content=item.content,
                    page_number=item.page_number,
                    section_title=item.section_title,
                    fused_score=item.fused_score,
                    reranker_score=item.reranker_score,
                )
                for item in verified.cited_evidence
            ],
        )

    @staticmethod
    def _build_response(
        document_id: uuid.UUID,
        claims: list[ClaimVerificationResponse],
    ) -> VerificationResponse:
        counts = Counter(item.verdict for item in claims)
        total = len(claims)
        support_points = counts["SUPPORTED"] + (0.5 * counts["PARTIALLY_SUPPORTED"])
        score = support_points / total if total else 0.0
        if not claims:
            overall = "NO_CLAIMS"
        elif counts["UNSUPPORTED"] or counts["CONTRADICTED"] or counts["NOT_VERIFIABLE"]:
            overall = "NEEDS_REVIEW"
        elif counts["PARTIALLY_SUPPORTED"]:
            overall = "PARTIALLY_SUPPORTED"
        else:
            overall = "SUPPORTED"
        return VerificationResponse(
            verification_id=uuid.uuid4(),
            document_id=document_id,
            overall_verdict=overall,
            support_score=round(score, 4),
            total_claims=total,
            verdict_counts=dict(counts),
            claims=claims,
            created_at=datetime.now(timezone.utc),
        )


answer_verification_service = AnswerVerificationService()
