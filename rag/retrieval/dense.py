import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.repositories.document_chunk import DocumentChunkRepository
from rag.embeddings.gateway import LiteLLMEmbeddingGateway, embedding_gateway
from rag.retrieval.types import DenseMatch, RetrievedChunk
from rag.vectorstore.pinecone_store import PineconeVectorStore, pinecone_vector_store


class DenseRetriever:
    def __init__(self, embeddings: LiteLLMEmbeddingGateway, vector_store: PineconeVectorStore) -> None:
        self.embeddings = embeddings
        self.vector_store = vector_store

    async def search(self, *, query: str, document_id: uuid.UUID, top_k: int = 10) -> list[DenseMatch]:
        query = query.strip()
        if not query:
            raise ValueError("Retrieval query cannot be empty.")
        response = await self.vector_store.query(
            vector=await self.embeddings.embed_query(query),
            document_id=str(document_id),
            top_k=top_k,
        )
        return [
            DenseMatch(
                chunk_id=uuid.UUID(self._match_value(match, "id")),
                score=float(self._match_value(match, "score")),
                rank=rank,
                metadata=dict(self._match_value(match, "metadata", {}) or {}),
            )
            for rank, match in enumerate(self._extract_matches(response), start=1)
        ]

    async def hydrate(self, db: AsyncSession, matches: list[DenseMatch]) -> list[RetrievedChunk]:
        chunks = await DocumentChunkRepository.get_by_ids(db, [match.chunk_id for match in matches])
        chunks_by_id = {chunk.id: chunk for chunk in chunks}
        results: list[RetrievedChunk] = []
        for match in matches:
            chunk = chunks_by_id.get(match.chunk_id)
            if chunk is None:
                continue
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    content=chunk.content,
                    score=match.score,
                    rank=match.rank,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    metadata={**match.metadata, "retrieval_source": "dense"},
                )
            )
        return results

    async def retrieve(self, db: AsyncSession, *, query: str, document_id: uuid.UUID, top_k: int = 10) -> list[RetrievedChunk]:
        return await self.hydrate(db, await self.search(query=query, document_id=document_id, top_k=top_k))

    @staticmethod
    def _extract_matches(response: Any) -> list[Any]:
        return list(response.get("matches", [])) if isinstance(response, dict) else list(response.matches or [])

    @staticmethod
    def _match_value(match: Any, name: str, default: Any = None) -> Any:
        return match.get(name, default) if isinstance(match, dict) else getattr(match, name, default)


dense_retriever = DenseRetriever(embedding_gateway, pinecone_vector_store)
