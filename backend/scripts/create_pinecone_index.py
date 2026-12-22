from pinecone import Pinecone, ServerlessSpec

from config import settings


def main() -> None:
    client = Pinecone(api_key=settings.pinecone_api_key.get_secret_value())

    index_name = settings.pinecone_index_name
    existing_indexes = client.list_indexes().names()

    if index_name in existing_indexes:
        description = client.describe_index(index_name)

        print(f"Index already exists: {index_name}")
        print(f"Dimension: {description.dimension}")
        print(f"Metric: {description.metric}")

        if description.dimension != settings.embedding_dimension:
            raise ValueError(
                "Existing Pinecone index has the wrong dimension. "
                f"Expected {settings.embedding_dimension}, "
                f"found {description.dimension}."
            )

        if description.metric != "dotproduct":
            raise ValueError(
                "Existing Pinecone index must use dotproduct. "
                f"Current metric: {description.metric}."
            )

        return

    client.create_index(
        name=index_name,
        dimension=settings.embedding_dimension,
        metric="dotproduct",
        spec=ServerlessSpec(
            cloud="aws",
            region="us-east-1",
        ),
    )

    print(f"Created Pinecone index: {index_name}")
    print(f"Dimension: {settings.embedding_dimension}")
    print("Metric: dotproduct")


if __name__ == "__main__":
    main()
