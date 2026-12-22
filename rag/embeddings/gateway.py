from typing import Any

from litellm import aembedding

from config import settings


class LiteLLMEmbeddingGateway:
    async def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        if not texts:
            return []

       
        response = await aembedding(
            model=settings.embedding_model,
            input=texts,
            api_key=settings.gemini_api_key.get_secret_value(),
            dimensions=settings.embedding_dimension,
        )

        data: list[Any] = list(response.data)

        def get_index(item: Any) -> int:
            if isinstance(item, dict):
                return int(item["index"])

            return int(item.index)

        data.sort(key=get_index)

        embeddings: list[list[float]] = []

        for item in data:
            if isinstance(item, dict):
                embedding = item["embedding"]
            else:
                embedding = item.embedding

            vector = list(embedding)

            if len(vector) != settings.embedding_dimension:
                raise ValueError(
                    "Embedding dimension mismatch: "
                    f"expected {settings.embedding_dimension}, "
                    f"received {len(vector)}."
                )

            embeddings.append(vector)

        if len(embeddings) != len(texts):
            raise RuntimeError(
                "Embedding provider returned a different number "
                "of embeddings than requested."
            )

        return embeddings

    async def embed_query(
        self,
        query: str,
    ) -> list[float]:
        embeddings = await self.embed_documents([query])
        return embeddings[0]


embedding_gateway = LiteLLMEmbeddingGateway()
