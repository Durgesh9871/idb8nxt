import asyncio
import logging
from dataclasses import replace
from typing import Any

from config import settings
from rag.retrieval.types import HybridRetrievedChunk


logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model: Any = None
        self._model_lock = asyncio.Lock()

    async def _get_model(self) -> Any:
        if self._model is not None:
            return self._model
        async with self._model_lock:
            if self._model is None:
                from sentence_transformers import CrossEncoder

                self._model = await asyncio.to_thread(CrossEncoder, self.model_name)
        return self._model

    async def rerank(
        self,
        *,
        query: str,
        candidates: list[HybridRetrievedChunk],
        top_k: int | None = None,
    ) -> list[HybridRetrievedChunk]:
        limit = top_k or settings.reranker_top_k
        if not candidates or not settings.reranker_enabled:
            return candidates[:limit]
        try:
            model = await self._get_model()
            scores = await asyncio.to_thread(
                model.predict,
                [(query, candidate.content) for candidate in candidates],
            )
            reranked = [
                replace(candidate, reranker_score=float(score))
                for candidate, score in zip(candidates, scores, strict=True)
            ]
            reranked.sort(
                key=lambda candidate: candidate.reranker_score
                if candidate.reranker_score is not None
                else float("-inf"),
                reverse=True,
            )
            return reranked[:limit]
        except Exception:
            if not settings.reranker_fail_open:
                raise
            logger.exception("Reranker failed; returning fused retrieval order")
            return candidates[:limit]


reranker = CrossEncoderReranker(settings.reranker_model)
