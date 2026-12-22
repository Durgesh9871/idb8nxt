import asyncio
from functools import partial
from typing import Any

from pinecone import Pinecone

from config import settings


class PineconeVectorStore:
    def __init__(self) -> None:
        client = Pinecone(
            api_key=settings.pinecone_api_key.get_secret_value(),
        )

        self.index = client.Index(
            settings.pinecone_index_name,
        )

    async def upsert(
        self,
        records: list[dict[str, Any]],
    ) -> None:
        if not records:
            return

        operation = partial(
            self.index.upsert,
            vectors=records,
            namespace=settings.pinecone_namespace,
        )

        await asyncio.to_thread(operation)




    async def query(
        self,
        *,
        vector: list[float],
        document_id: str,
        top_k: int = 10,
    ):
        operation = partial(
            self.index.query,
            vector=vector,
            top_k=top_k,
            namespace=settings.pinecone_namespace,
            filter={
                "document_id": {
                    "$eq": document_id,
                }
            },
            include_metadata=True,
        )

        return await asyncio.to_thread(operation)


pinecone_vector_store = PineconeVectorStore()
