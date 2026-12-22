import math
from typing import Any

from litellm import aembedding

from config import settings


def normalize_vector(vector: list[float]) -> list[float]:
    magnitude = math.sqrt(sum(value * value for value in vector))
    if magnitude == 0:
        raise ValueError("Cannot normalize a zero embedding.")
    return [value / magnitude for value in vector]


class LiteLLMEmbeddingGateway:
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = await aembedding(
            model=settings.embedding_model,
            input=texts,
            api_key=settings.gemini_api_key.get_secret_value(),
            dimensions=settings.embedding_dimension,
        )
        data: list[Any] = list(response.data)
        data.sort(key=lambda item: int(item["index"] if isinstance(item, dict) else item.index))
        embeddings: list[list[float]] = []
        for item in data:
            raw = item["embedding"] if isinstance(item, dict) else item.embedding
            vector = list(raw)
            if len(vector) != settings.embedding_dimension:
                raise ValueError(
                    "Embedding dimension mismatch: "
                    f"expected {settings.embedding_dimension}, received {len(vector)}."
                )
            embeddings.append(normalize_vector(vector))
        if len(embeddings) != len(texts):
            raise RuntimeError("Embedding provider returned an unexpected number of embeddings.")
        return embeddings

    async def embed_query(self, query: str) -> list[float]:
        if not query.strip():
            raise ValueError("Embedding query cannot be empty.")
        return (await self.embed_documents([query.strip()]))[0]


embedding_gateway = LiteLLMEmbeddingGateway()
