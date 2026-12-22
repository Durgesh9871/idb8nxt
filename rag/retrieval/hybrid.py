import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from rag.retrieval.dense import dense_retriever
from rag.retrieval.fusion import reciprocal_rank_fusion
from rag.retrieval.sparse import sparse_retriever
from rag.retrieval.types import HybridRetrievedChunk


class HybridRetriever:
    async def retrieve(
        self,
        db: AsyncSession,
        *,
        query: str,
        document_id: uuid.UUID,
        dense_top_k: int = 20,
        sparse_top_k: int = 20,
        final_top_k: int = 10,
    ) -> list[HybridRetrievedChunk]:
        dense_results, sparse_results = await asyncio.gather(
            dense_retriever.retrieve(
                db=db,
                query=query,
                document_id=document_id,
                top_k=dense_top_k,
            ),
            sparse_retriever.retrieve(
                db=db,
                query=query,
                document_id=document_id,
                top_k=sparse_top_k,
            ),
        )

        return reciprocal_rank_fusion(
            dense_results=dense_results,
            sparse_results=sparse_results,
            top_k=final_top_k,
        )


hybrid_retriever = HybridRetriever()
