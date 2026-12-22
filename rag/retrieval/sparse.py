import uuid

from sqlalchemy import desc, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import DocumentChunk
from rag.retrieval.types import RetrievedChunk


class SparseRetriever:
    async def retrieve(
        self,
        db: AsyncSession,
        *,
        query: str,
        document_id: uuid.UUID,
        top_k: int = 10,
    ) -> list[RetrievedChunk]:
        query = query.strip()

        if not query:
            raise ValueError("Retrieval query cannot be empty.")

        english = literal_column("'english'::regconfig")

        search_vector = func.to_tsvector(
            english,
            DocumentChunk.content,
        )

        search_query = func.websearch_to_tsquery(
            english,
            query,
        )

        rank_score = func.ts_rank_cd(
            search_vector,
            search_query,
        ).label("rank_score")

        statement = (
            select(
                DocumentChunk,
                rank_score,
            )
            .where(
                DocumentChunk.document_id == document_id,
                search_vector.op("@@")(search_query),
            )
            .order_by(desc(rank_score))
            .limit(top_k)
        )

        rows = (await db.execute(statement)).all()

        return [
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                content=chunk.content,
                score=float(score or 0),
                rank=rank,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                metadata={
                    **chunk.chunk_metadata,
                    "retrieval_source": "sparse",
                },
            )
            for rank, (chunk, score) in enumerate(
                rows,
                start=1,
            )
        ]


sparse_retriever = SparseRetriever()
