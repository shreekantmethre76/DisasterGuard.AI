
import json
import faiss
from pathlib import Path

from backend.rag.document_loader import load_documents
from backend.rag.text_chunker import create_chunks

from backend.rag.embeddings import (
    generate_embeddings,
    MODEL_NAME
)


BASE_DIR = Path(__file__).resolve().parents[2]

VECTOR_DB_DIR = BASE_DIR / "vector_db"

INDEX_PATH = VECTOR_DB_DIR / "disaster_index.faiss"

METADATA_PATH = VECTOR_DB_DIR / "chunks.json"


def build_vector_store():

    VECTOR_DB_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    documents = load_documents()

    all_chunks = create_chunks(documents)

    # Remove cover pages and very short chunks
    chunks = [
        chunk for chunk in all_chunks
        if chunk["word_count"] >= 20
    ]

    if not chunks:
        raise ValueError("No useful text chunks found.")

    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    print("Generating embeddings...")

    embeddings = generate_embeddings(texts)

    dimension = embeddings.shape[1]

    # Inner product on normalized vectors
    # is equivalent to cosine similarity
    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    faiss.write_index(
        index,
        str(INDEX_PATH)
    )

    metadata = {
        "embedding_model": MODEL_NAME,
        "dimension": dimension,
        "total_chunks": len(chunks),
        "chunks": chunks
    }

    with open(
        METADATA_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n========== VECTOR DATABASE ==========")

    print("Original chunks:", len(all_chunks))
    print("Filtered chunks:", len(all_chunks) - len(chunks))
    print("Indexed chunks:", len(chunks))
    print("Embedding dimension:", dimension)
    print("FAISS vectors:", index.ntotal)

    print("\nIndex saved:", INDEX_PATH)
    print("Metadata saved:", METADATA_PATH)

    print("\nFAISS vector database created successfully!")


def load_vector_store():

    if not INDEX_PATH.exists():
        raise FileNotFoundError("FAISS index not found.")

    if not METADATA_PATH.exists():
        raise FileNotFoundError("Chunk metadata not found.")

    index = faiss.read_index(str(INDEX_PATH))

    with open(
        METADATA_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        metadata = json.load(file)

    if metadata["embedding_model"] != MODEL_NAME:
        raise ValueError("Embedding model mismatch.")

    if index.d != metadata["dimension"]:
        raise ValueError("Embedding dimension mismatch.")

    if index.ntotal != len(metadata["chunks"]):
        raise ValueError("Index and metadata count mismatch.")

    return index, metadata["chunks"]


if __name__ == "__main__":

    build_vector_store()
