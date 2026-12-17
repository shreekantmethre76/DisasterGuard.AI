import numpy as np
from threading import Lock


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_embedding_model = None
_model_lock = Lock()


def get_embedding_model():

    global _embedding_model

    with _model_lock:

        if _embedding_model is None:

            # Import only when embeddings are required.
            from sentence_transformers import SentenceTransformer

            _embedding_model = SentenceTransformer(
                MODEL_NAME,
                device="cpu"
            )

        return _embedding_model


def generate_embeddings(texts):

    if not texts:
        raise ValueError("No text provided for embeddings.")

    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        batch_size=8,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True
    )

    return np.asarray(
        embeddings,
        dtype=np.float32
    )


if __name__ == "__main__":

    texts = [
        "Flood safety precautions",
        "Earthquake preparedness",
        "Cyclone evacuation guidelines",
        "Landslide safety measures"
    ]

    embeddings = generate_embeddings(texts)

    print("Embedding model:", MODEL_NAME)
    print("Total texts:", len(texts))
    print("Embedding shape:", embeddings.shape)
    print("Data type:", embeddings.dtype)

    print("\nEmbedding generation successful!")