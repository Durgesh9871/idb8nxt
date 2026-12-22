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
        return self._preserve_source_leaders(reranked, candidates)

    @staticmethod
    def _preserve_source_leaders(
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

        combined: list[HybridRetrievedChunk] = []
        seen = set()
        # Source leaders come first so the downstream evidence character cap
        # cannot discard them after long reranked chunks consume the budget.
        for item in [*dense_leaders, *sparse_leaders, *reranked]:
            if item.chunk_id in seen:
                continue
            seen.add(item.chunk_id)
            combined.append(item)
        return combined


retrieval_pipeline = RetrievalPipeline(hybrid_retriever, reranker)
