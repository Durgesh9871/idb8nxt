
import asyncio

from rag.embeddings.gateway import embedding_gateway


async def main() -> None:
    vector = await embedding_gateway.embed_query(
        "What information does the privacy policy collect?"
    )

    print("dimension:", len(vector))
    print("preview:", vector[:5])


if __name__ == "__main__":
    asyncio.run(main())
