import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from rag.guardrails.input import validate_query
from rag.retrieval.hybrid import HybridRetriever, hybrid_retriever
from rag.retrieval.reranker import CrossEncoderReranker, reranker
from rag.retrieval.types import HybridRetrievedChunk


class RetrievalPipeline:
    def __init__(self, retriever: HybridRetriever, result_reranker: CrossEncoderReranker) -> None:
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
        return await self.result_reranker.rerank(
            query=clean_query,
            candidates=candidates,
            top_k=final_top_k or settings.reranker_top_k,
        )


retrieval_pipeline = RetrievalPipeline(hybrid_retriever, reranker)
