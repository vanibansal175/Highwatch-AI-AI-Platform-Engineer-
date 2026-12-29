import os
import httpx
import numpy as np
import faiss
from sklearn.feature_extraction.text import HashingVectorizer

MODEL = os.getenv("EMBED_MODEL", "hash")
URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
vectorizer = HashingVectorizer(
    n_features=4096, alternate_sign=False, stop_words="english"
)


def encode(texts, query=False):
    if MODEL.startswith("nomic-embed-text"):
        prefix = "search_query: " if query else "search_document: "
        texts = [prefix + t for t in texts]
    if MODEL == "hash":
        return vectorizer.transform(texts).toarray().astype("float32")
    rows = []
    for i in range(0, len(texts), 32):
        response = httpx.post(
            URL + "/api/embed",
            json={"model": MODEL, "input": texts[i : i + 32]},
            timeout=180,
            trust_env=False,
        )
        rows.extend(response.raise_for_status().json()["embeddings"])
    matrix = np.array(rows, dtype="float32")
    faiss.normalize_L2(matrix)
    return matrix
