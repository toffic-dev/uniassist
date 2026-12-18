"""Sentence-BERT embeddings (all-MiniLM-L6-v2, 384 dimensions).

Uses fastembed, which runs the same model through ONNX Runtime. It needs far less memory and disk space
than PyTorch, which suits a small Render instance. The model downloads (~90 MB) on first use.
"""
import hashlib
import logging

import numpy as np

log = logging.getLogger(__name__)


class Embedder:
    def __init__(self, model_name: str):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name=model_name)

    def embed(self, texts: list[str]) -> np.ndarray:
        vecs = np.array(list(self.model.embed(texts, batch_size=32)), dtype=np.float32)
        return _unit(vecs)

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]


class HashEmbedder:
    """Deterministic bag-of-words embedder used in tests (no model download)."""

    def __init__(self, dim: int = 384):
        self.dim = dim

    def embed(self, texts: list[str]) -> np.ndarray:
        from .text import tokens

        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in tokens(t):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
        return _unit(out)

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]


def _unit(vecs: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vecs / norms
