from rag.retrieval.types import HybridRetrievedChunk


def bounded_evidence(
    candidates: list[HybridRetrievedChunk],
    *,
    max_characters: int,
) -> list[HybridRetrievedChunk]:
    selected: list[HybridRetrievedChunk] = []
    seen: set = set()
    used = 0
    for candidate in candidates:
        if candidate.chunk_id in seen or not candidate.content.strip():
            continue
        remaining = max_characters - used
        if remaining <= 0:
            break
        if len(candidate.content) > remaining:
            continue
        selected.append(candidate)
        seen.add(candidate.chunk_id)
        used += len(candidate.content)
    return selected
