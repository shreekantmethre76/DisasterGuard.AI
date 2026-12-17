import os
import json

from pathlib import Path
from threading import Lock


BASE_DIR = Path(__file__).resolve().parents[2]

METADATA_PATH = BASE_DIR / "vector_db" / "chunks.json"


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

        self.vectorizer = None
        self.tfidf_matrix = None

        self.loaded_mode = None
        self.load_lock = Lock()

    def get_mode(self):

        default_mode = (
            "tfidf"
            if os.getenv("APP_ENV", "").lower() == "production"
            else "semantic"
        )

        mode = os.getenv(
            "RAG_RETRIEVAL_MODE",
            default_mode
        ).strip().lower()

        if mode not in ("semantic", "tfidf"):
            raise ValueError("Invalid RAG retrieval mode.")

        return mode

    def load(self):

        mode = self.get_mode()

        with self.load_lock:

            if self.loaded_mode == mode:
                return

            if mode == "tfidf":

                from sklearn.feature_extraction.text import (
                    TfidfVectorizer
                )

                with open(
                    METADATA_PATH,
                    "r",
                    encoding="utf-8"
                ) as file:

                    metadata = json.load(file)

                chunks = metadata["chunks"]

                if not chunks:
                    raise ValueError("No document chunks found.")

                vectorizer = TfidfVectorizer(
                    lowercase=True,
                    stop_words="english",
                    ngram_range=(1, 2),
                    max_features=5000,
                    sublinear_tf=True
                )

                matrix = vectorizer.fit_transform(
                    [chunk["text"] for chunk in chunks]
                )

                self.chunks = chunks
                self.vectorizer = vectorizer
                self.tfidf_matrix = matrix
                self.index = None

            else:

                from backend.rag.vector_store import (
                    load_vector_store
                )

                self.index, self.chunks = load_vector_store()

                self.vectorizer = None
                self.tfidf_matrix = None

            self.loaded_mode = mode

            print("RAG retrieval mode:", mode)
            print("Available chunks:", len(self.chunks))

    def get_category(self, chunk):

        source_path = chunk["source_path"]
        page = chunk["page"]

        page_mapping = PAGE_CATEGORIES.get(
            source_path,
            {}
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

        if self.loaded_mode == "tfidf":

            from sklearn.metrics.pairwise import (
                cosine_similarity
            )

            query_text = question

            if disaster_type:
                query_text += " " + disaster_type

            query_vector = self.vectorizer.transform(
                [query_text]
            )

            scores = cosine_similarity(
                query_vector,
                self.tfidf_matrix
            )[0]

            indices = scores.argsort()[::-1]

            ranked_results = [
                (float(scores[index]), int(index))
                for index in indices
                if scores[index] > 0
            ]

        else:

            from backend.rag.embeddings import (
                generate_embeddings
            )

            query_embedding = generate_embeddings(
                [question]
            )

            scores, indices = self.index.search(
                query_embedding,
                self.index.ntotal
            )

            ranked_results = zip(
                scores[0],
                indices[0]
            )

        results = []

        for score, index in ranked_results:

            if index < 0:
                continue

            chunk = self.chunks[int(index)]

            category = self.get_category(chunk)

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

    questions = {
        "flood": "What should I do during a flood?",
        "earthquake": "How can I stay safe during an earthquake?",
        "cyclone": "What precautions should I take during a cyclone?",
        "landslide": "How can I stay safe during a landslide?"
    }

    print("=" * 60)
    print("DISASTERGUARD AI - RETRIEVAL TEST")
    print("=" * 60)

    for disaster, question in questions.items():

        results = disaster_retriever.retrieve(
            question=question,
            disaster_type=disaster,
            top_k=3
        )

        print("\nDisaster:", disaster)
        print("Question:", question)
        print("Retrieved passages:", len(results))

        for result in results:

            print(
                "Page:", result["page"],
                "| Category:", result["category"],
                "| Similarity:", result["similarity_score"]
            )

    print("\nRetrieval test completed.")