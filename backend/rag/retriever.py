
from backend.rag.embeddings import generate_embeddings
from backend.rag.vector_store import load_vector_store


DISASTER_TYPES = [
    "flood",
    "earthquake",
    "cyclone",
    "landslide"
]


PAGE_CATEGORIES = {
    "general/nidm_disaster_guidelines.pdf": {
        1: "cover",
        2: "general",
        3: "general",
        4: "flood",
        5: "cyclone",
        6: "fire",
        7: "landslide",
        8: "drought",
        9: "tsunami",
        10: "epidemic",
        11: "earthquake",
        12: "general"
    }
}


class DisasterRetriever:

    def __init__(self):

        self.index = None
        self.chunks = None

    def load(self):

        if self.index is None:

            self.index, self.chunks = load_vector_store()

    def get_category(self, chunk):

        source_path = chunk["source_path"]

        page = chunk["page"]

        page_mapping = PAGE_CATEGORIES.get(
            source_path, {}
        )

        return page_mapping.get(
            page,
            chunk["category"]
        )

    def retrieve(
        self,
        question,
        disaster_type=None,
        top_k=3
    ):

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty.")

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        if disaster_type is not None:

            disaster_type = disaster_type.strip().lower()

            if disaster_type not in DISASTER_TYPES:
                raise ValueError("Unsupported disaster type.")

        self.load()

        query_embedding = generate_embeddings(
            [question]
        )

        # Search all indexed chunks before filtering
        scores, indices = self.index.search(
            query_embedding,
            self.index.ntotal
        )

        results = []

        for score, index in zip(scores[0], indices[0]):

            if index < 0:
                continue

            chunk = self.chunks[int(index)]

            category = self.get_category(chunk)

            # Keep only the requested disaster
            if disaster_type is not None:

                if category != disaster_type:
                    continue

            results.append({
                "chunk_id": chunk["chunk_id"],
                "text": chunk["text"],
                "source": chunk["source"],
                "source_url": chunk["source_url"],
                "page": chunk["page"],
                "category": category,
                "similarity_score": round(float(score), 4)
            })

            if len(results) >= top_k:
                break

        return results


disaster_retriever = DisasterRetriever()


if __name__ == "__main__":

    question = "What should I do during an earthquake?"

    results = disaster_retriever.retrieve(
        question=question,
        disaster_type="earthquake",
        top_k=3
    )

    print("=" * 60)
    print("DISASTERGUARD AI - FILTERED RETRIEVAL")
    print("=" * 60)

    print("Question:", question)
    print("Retrieved passages:", len(results))

    for rank, result in enumerate(results, start=1):

        print("\n" + "-" * 50)

        print("Rank:", rank)
        print("Category:", result["category"])
        print("Similarity:", result["similarity_score"])
        print("Source:", result["source"])
        print("Page:", result["page"])

        print("\nText:")
        print(result["text"])

    print("\nFiltered retrieval completed!")
