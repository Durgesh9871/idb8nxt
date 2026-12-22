import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from rag.retrieval.dense import DenseRetriever, dense_retriever
from rag.retrieval.fusion import reciprocal_rank_fusion
from rag.retrieval.sparse import SparseRetriever, sparse_retriever
from rag.retrieval.types import HybridRetrievedChunk


class HybridRetriever:
    def __init__(self, dense: DenseRetriever, sparse: SparseRetriever) -> None:
        self.dense = dense
        self.sparse = sparse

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
        # Only the sparse call uses `db` while external Gemini/Pinecone work runs in parallel.
        dense_task = asyncio.create_task(
            self.dense.search(query=query, document_id=document_id, top_k=dense_top_k)
        )
        try:
            sparse_results = await self.sparse.retrieve(
                db=db, query=query, document_id=document_id, top_k=sparse_top_k
            )
            dense_matches = await dense_task
        except BaseException:
            if not dense_task.done():
                dense_task.cancel()
            await asyncio.gather(dense_task, return_exceptions=True)
            raise
        dense_results = await self.dense.hydrate(db, dense_matches)
        return reciprocal_rank_fusion(
            dense_results=dense_results,
            sparse_results=sparse_results,
            top_k=final_top_k,
        )


hybrid_retriever = HybridRetriever(dense_retriever, sparse_retriever)
