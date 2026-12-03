"""Shared embedder used from Day 7 onward.

Backends (EMBED_BACKEND in .env):
  - "st"   : sentence-transformers model (EMBED_MODEL). Real dense embeddings. Needs
             `uv pip install -e ".[models]"` and internet on first run to download the model.
  - "lsa"  : offline fallback. TF-IDF over word + character n-grams, reduced with SVD (LSA).
             Works without downloads, but it only captures shared words and spellings,
             not true meaning.
  - "auto" : "st" if sentence-transformers is installed, otherwise "lsa".

All vectors are L2-normalised, so dot product = cosine similarity.
"""

import os

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.preprocessing import Normalizer

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class Embedder:
    def __init__(self, backend: str | None = None, model: str | None = None):
        backend = (backend or os.getenv("EMBED_BACKEND", "auto")).lower()
        if backend == "auto":
            try:
                import sentence_transformers  # noqa: F401
                backend = "st"
            except ImportError:
                backend = "lsa"
        self.backend = backend
        self.model_name = model or os.getenv("EMBED_MODEL", DEFAULT_MODEL)
        self._model = None
        if backend == "st":
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        elif backend != "lsa":
            raise ValueError(f"unknown EMBED_BACKEND {backend!r}")

    @property
    def name(self) -> str:
        return self.model_name if self.backend == "st" else "lsa-tfidf-fallback"

    def fit(self, corpus: list[str]) -> "Embedder":
        """LSA learns its vocabulary from the corpus; sentence-transformers needs no fitting."""
        if self.backend == "lsa":
            tfidf = FeatureUnion([
                ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
            ])
            n_comp = max(2, min(256, len(corpus) - 1))
            self._model = make_pipeline(tfidf, TruncatedSVD(n_components=n_comp, random_state=0), Normalizer())
            self._model.fit(corpus)
        return self

    def encode(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("call fit(corpus) first for the lsa backend")
        if self.backend == "st":
            return self._model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return self._model.transform(texts).astype(np.float32)

    @property
    def dim(self) -> int:
        return int(self.encode(["x"]).shape[1])
