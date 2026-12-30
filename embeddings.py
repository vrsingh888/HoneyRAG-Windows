"""CPU-only BGE-small embeddings (384 dimensions) for modest Windows systems."""
from functools import lru_cache
import numpy as np
from config import EMBEDDING_MODEL, EMBEDDING_DIM
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    dimension = model.get_sentence_embedding_dimension()
    if dimension != EMBEDDING_DIM:
        raise ValueError(f"Expected {EMBEDDING_DIM}-dimensional vectors, received {dimension}")
    return model

def encode_documents(texts: list[str]) -> list[list[float]]:
    vectors = get_embedding_model().encode(texts, normalize_embeddings=True,
                                           convert_to_numpy=True, show_progress_bar=False,
                                           batch_size=8)
    return np.asarray(vectors, dtype=np.float32).tolist()

def encode_query(text: str) -> list[float]:
    return encode_documents([QUERY_PREFIX + text])[0]
