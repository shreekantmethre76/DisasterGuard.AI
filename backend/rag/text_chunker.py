
from backend.rag.document_loader import load_documents


def create_chunks(
    documents,
    chunk_size=150,
    overlap=30
):

    if not 0 <= overlap < chunk_size:
        raise ValueError("Invalid chunk size or overlap.")

    chunks = []

    step = chunk_size - overlap

    for document in documents:

        words = document["text"].split()

        for start in range(0, len(words), step):

            end = min(start + chunk_size, len(words))

            chunk_text = " ".join(words[start:end])

            if not chunk_text:
                continue

            chunks.append({
                "chunk_id": len(chunks),
                "text": chunk_text,
                "source": document["source"],
                "source_path": document["source_path"],
                "source_url": document["source_url"],
                "page": document["page"],
                "category": document["category"],
                "word_count": end - start
            })

            if end == len(words):
                break

    return chunks


if __name__ == "__main__":

    documents = load_documents()

    chunks = create_chunks(documents)

    print("=" * 50)
    print("DISASTERGUARD AI - TEXT CHUNKING")
    print("=" * 50)

    print("Total readable pages:", len(documents))
    print("Total chunks:", len(chunks))

    if chunks:

        print("\nFirst chunk:")
        print(chunks[0]["text"])

        print("\nSource:", chunks[0]["source"])
        print("Page:", chunks[0]["page"])
        print("Words:", chunks[0]["word_count"])

        print("\nText chunking completed successfully!")
