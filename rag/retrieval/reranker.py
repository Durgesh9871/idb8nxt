import asyncio
import logging
from dataclasses import replace
from typing import Any

from config import settings
from rag.retrieval.types import HybridRetrievedChunk


logger = logging.getLogger(__name__)


class FlashRankReranker:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model: Any = None
        self._model_lock = asyncio.Lock()

    async def _get_model(self) -> Any:
        if self._model is not None:
            return self._model
        async with self._model_lock:
            if self._model is None:
                from flashrank import Ranker

                self._model = await asyncio.to_thread(
                    Ranker,
                    model_name=self.model_name,
                )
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
            from flashrank import RerankRequest

            model = await self._get_model()
            passages = [
                {
                    "id": str(index),
                    "text": candidate.content,
                    "meta": {"candidate_index": index},
                }
                for index, candidate in enumerate(candidates)
            ]
            request = RerankRequest(query=query, passages=passages)
            results = await asyncio.to_thread(model.rerank, request)

            reranked: list[HybridRetrievedChunk] = []
            for result in results:
                candidate_index = int(result["meta"]["candidate_index"])
                reranked.append(
                    replace(
                        candidates[candidate_index],
                        reranker_score=float(result["score"]),
                    )
                )
            return reranked[:limit]
        except Exception:
            if not settings.reranker_fail_open:
                raise
            logger.exception("Reranker failed; returning fused retrieval order")
            return candidates[:limit]


reranker = FlashRankReranker(settings.reranker_model)
