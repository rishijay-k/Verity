from app.indexing.config import COLLECTION
from app.indexing.embeddings import EmbeddingEngine
from app.indexing.service import index_all
from app.indexing.vector_store import create_client


def main():
    client = create_client()
    engine = EmbeddingEngine()

    try:
        indexed = index_all(client, engine)

        count = client.count(
            collection_name=COLLECTION,
            exact=True,
        ).count

        print(f"Processed chunks: {indexed}")
        print(f"Stored points: {count}")

    finally:
        client.close()


if __name__ == "__main__":
    main()
