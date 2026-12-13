"""Persistent vector database for operational knowledge."""

import chromadb

from config import BASE_DIR
from llm_provider import get_llm_provider


VECTOR_DB_PATH = BASE_DIR / "vector_db"
KNOWLEDGE_PATH = BASE_DIR / "knowledge"

COLLECTION_NAME = "order_runbooks_nomic_v1"


def get_collection():

    client = chromadb.PersistentClient(
        path=str(VECTOR_DB_PATH)
    )

    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None,
        metadata={"hnsw:space": "cosine"}
    )


def index_knowledge():

    collection = get_collection()
    provider = get_llm_provider()

    indexed = 0

    for path in sorted(
        KNOWLEDGE_PATH.glob("*_runbook.md")
    ):

        if path.is_symlink():
            continue

        content = path.read_text(
            encoding="utf-8-sig"
        )[:4000]

        if not content.strip():
            continue

        vector = provider.embed(
            "search_document: " + content
        )

        collection.upsert(
            ids=[path.name],
            documents=[content],
            embeddings=[vector],
            metadatas=[
                {
                    "filename": path.name,
                    "type": "runbook"
                }
            ]
        )

        indexed += 1

        print("Indexed:", path.name)

    return indexed


def search_knowledge(query, top_k=1):

    collection = get_collection()

    if not query.strip() or collection.count() == 0:
        return []

    provider = get_llm_provider()

    query_vector = provider.embed(
        "search_query: " + query
    )

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection.count()),
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    matches = []

    for document, metadata, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):

        matches.append({
            "document": metadata["filename"],
            "content": document,
            "distance": float(distance),
            "similarity": round(1 - distance, 4)
        })

    return matches


if __name__ == "__main__":

    count = index_knowledge()

    print("\nIndexed runbooks:", count)

    print(
        "Total stored documents:",
        get_collection().count()
    )