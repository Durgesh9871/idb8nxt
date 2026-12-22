import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from rag.guardrails.input import validate_query
from rag.retrieval.hybrid import HybridRetriever, hybrid_retriever
from rag.retrieval.reranker import FlashRankReranker, reranker
from rag.retrieval.types import HybridRetrievedChunk


class RetrievalPipeline:
    def __init__(self, retriever: HybridRetriever, result_reranker: FlashRankReranker) -> None:
        self.retriever = retriever
        self.result_reranker = result_reranker

    async def retrieve(
        self,
        db: AsyncSession,
        *,
        query: str,
        document_id: uuid.UUID,
        candidate_top_k: int = 20,
        final_top_k: int | None = None,
    ) -> list[HybridRetrievedChunk]:
        clean_query = validate_query(query)
        candidates = await self.retriever.retrieve(
            db=db,
            query=clean_query,
            document_id=document_id,
            dense_top_k=candidate_top_k,
            sparse_top_k=candidate_top_k,
            final_top_k=candidate_top_k,
        )
        reranked = await self.result_reranker.rerank(
            query=clean_query,
            candidates=candidates,
            top_k=final_top_k or settings.reranker_top_k,
        )
        return self._preserve_source_leaders(clean_query, reranked, candidates)

    @staticmethod
    def _preserve_source_leaders(
        query: str,
        reranked: list[HybridRetrievedChunk],
        candidates: list[HybridRetrievedChunk],
    ) -> list[HybridRetrievedChunk]:
        """Keep decisive dense/sparse hits that a small reranker may demote.

        Negation is a common reranker failure mode. Preserving a few source
        leaders improves contradiction detection without changing the query.
        """
        rescue_k = settings.retrieval_source_rescue_k
        dense_leaders = sorted(
            (item for item in candidates if item.dense_rank is not None),
            key=lambda item: item.dense_rank or 10**9,
        )[:rescue_k]
        sparse_leaders = sorted(
            (item for item in candidates if item.sparse_rank is not None),
            key=lambda item: item.sparse_rank or 10**9,
        )[:rescue_k]
        negation_leaders = RetrievalPipeline._negation_rescues(query, candidates)

        combined: list[HybridRetrievedChunk] = []
        seen = set()
        # Negation and source leaders come first so the downstream evidence
        # character cap cannot discard decisive contradiction evidence.
        for item in [*negation_leaders, *dense_leaders, *sparse_leaders, *reranked]:
            if item.chunk_id in seen:
                continue
            seen.add(item.chunk_id)
            combined.append(item)
        return combined

    @staticmethod
    def _negation_rescues(
        query: str,
        candidates: list[HybridRetrievedChunk],
    ) -> list[HybridRetrievedChunk]:
        query_terms = RetrievalPipeline._lexical_terms(query)
        if not query_terms:
            return []
        negation = re.compile(
            r"\b(?:no|not|never|without|cannot|can't|do not|does not|will not)\b",
            flags=re.IGNORECASE,
        )
        scored: list[tuple[int, float, HybridRetrievedChunk]] = []
        for candidate in candidates:
            if not negation.search(candidate.content):
                continue
            content_terms = RetrievalPipeline._lexical_terms(candidate.content)
            overlap = len(query_terms & content_terms)
            if overlap < 2:
                continue
            scored.append((overlap, candidate.fused_score, candidate))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [
            item[2]
            for item in scored[: settings.retrieval_negation_rescue_k]
        ]

    @staticmethod
    def _lexical_terms(text: str) -> set[str]:
        stopwords = {
            "a", "an", "and", "are", "at", "for", "from", "in", "is",
            "of", "on", "or", "the", "to", "with",
        }
        terms: set[str] = set()
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            if token in stopwords or len(token) < 3:
                continue
            if token.endswith("ies") and len(token) > 4:
                token = token[:-3] + "y"
            elif token.endswith("s") and not token.endswith("ss") and len(token) > 3:
                token = token[:-1]
            terms.add(token)
        return terms


retrieval_pipeline = RetrievalPipeline(hybrid_retriever, reranker)
