"""Local embedding + reranking models (sentence-transformers, loaded lazily).

Install with: pip install -e ".[ml]". Imports happen inside the loaders so the rest of the package
(and CI) works without PyTorch.
"""

from typing import Protocol

import numpy as np

EMBED_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
# bge models expect this prefix on queries (not on documents)
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> np.ndarray: ...  # (n, dim), unit-length rows
    def embed_query(self, text: str) -> np.ndarray: ...  # (dim,), unit length


class Reranker(Protocol):
    def score(self, query: str, texts: list[str]) -> np.ndarray: ...  # higher = more relevant


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = EMBED_MODEL, query_prefix: str = BGE_QUERY_PREFIX):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self.query_prefix = query_prefix

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, normalize_embeddings=True)

    def embed_query(self, text: str) -> np.ndarray:
        return self.model.encode(self.query_prefix + text, normalize_embeddings=True)


class CrossEncoderReranker:
    """Reads query + text TOGETHER: slower than embeddings, but more accurate."""

    def __init__(self, model_name: str = RERANK_MODEL):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name)

    def score(self, query: str, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.predict([(query, t) for t in texts]))
