from rag.retrieval.types import (
    HybridRetrievedChunk,
    RetrievedChunk,
)


def reciprocal_rank_fusion(
    dense_results: list[RetrievedChunk],
    sparse_results: list[RetrievedChunk],
    *,
    rrf_k: int = 60,
    top_k: int = 10,
) -> list[HybridRetrievedChunk]:
    if rrf_k <= 0:
        raise ValueError("rrf_k must be greater than zero.")

    candidates: dict = {}

    for result in dense_results:
        candidate = candidates.setdefault(
            result.chunk_id,
            {
                "result": result,
                "dense_rank": None,
                "sparse_rank": None,
                "dense_score": None,
                "sparse_score": None,
                "fused_score": 0.0,
            },
        )

        candidate["dense_rank"] = result.rank
        candidate["dense_score"] = result.score
        candidate["fused_score"] += 1 / (rrf_k + result.rank)

    for result in sparse_results:
        candidate = candidates.setdefault(
            result.chunk_id,
            {
                "result": result,
                "dense_rank": None,
                "sparse_rank": None,
                "dense_score": None,
                "sparse_score": None,
                "fused_score": 0.0,
            },
        )

        candidate["sparse_rank"] = result.rank
        candidate["sparse_score"] = result.score
        candidate["fused_score"] += 1 / (rrf_k + result.rank)

    fused = []

    for candidate in candidates.values():
        result = candidate["result"]

        fused.append(
            HybridRetrievedChunk(
                chunk_id=result.chunk_id,
                document_id=result.document_id,
                content=result.content,
                fused_score=candidate["fused_score"],
                dense_rank=candidate["dense_rank"],
                sparse_rank=candidate["sparse_rank"],
                dense_score=candidate["dense_score"],
                sparse_score=candidate["sparse_score"],
                page_number=result.page_number,
                section_title=result.section_title,
                metadata=result.metadata,
            )
        )

    fused.sort(
        key=lambda item: item.fused_score,
        reverse=True,
    )

    return fused[:top_k]
