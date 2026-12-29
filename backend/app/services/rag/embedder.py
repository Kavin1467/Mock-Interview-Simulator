"""Local text embedding service.

Primary backend: sentence-transformers (all-MiniLM-L6-v2, 384-dim) cached in %APPDATA%.
Offline/lightweight fallback: deterministic 384-dim feature-hashed sublinear TF + char-ngram
L2-normalized embeddings so local semantic search & AES work out-of-the-box with zero cloud
or heavy download requirements.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
import threading
from collections import Counter
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 384
DEFAULT_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "has", "have",
    "in", "is", "it", "its", "of", "on", "or", "that", "the", "this", "to", "was", "were",
    "will", "with", "you", "your", "i", "we", "our", "they", "their", "can", "into", "about",
}


def _hash_feature(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "little", signed=False)
    idx = val % dim
    sign = 1.0 if ((val >> 32) & 1) == 0 else -1.0
    return idx, sign


def _hashed_embed_one(text: str, dim: int = EMBEDDING_DIM) -> np.ndarray:
    vec = np.zeros(dim, dtype=np.float32)
    tokens = [
        t for t in re.findall(r"[a-z0-9+#.]{2,}", text.lower())
        if t not in _STOP_WORDS
    ]
    if not tokens:
        return vec

    counts = Counter(tokens)
    for tok, freq in counts.items():
        weight = 1.0 + math.log(freq)
        idx, sign = _hash_feature(f"w:{tok}", dim)
        vec[idx] += sign * weight * 1.6

        # Character 4-grams help match morphological variants (e.g., migrate/migrations)
        if len(tok) >= 4:
            padded = f"<{tok}>"
            for i in range(len(padded) - 3):
                ng = padded[i : i + 4]
                n_idx, n_sign = _hash_feature(f"c:{ng}", dim)
                vec[n_idx] += n_sign * weight * 0.25

    # Word bigrams capture short technical phrases (e.g., "machine learning", "rest api")
    for i in range(len(tokens) - 1):
        bg = f"{tokens[i]}_{tokens[i + 1]}"
        b_idx, b_sign = _hash_feature(f"b:{bg}", dim)
        vec[b_idx] += b_sign * 0.9

    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec


class EmbeddingService:
    """Thread-safe embedder with graceful offline MiniLM -> hashed TF fallback."""

    def __init__(self, models_dir: Path, model_name: str = DEFAULT_MODEL_NAME) -> None:
        self.models_dir = models_dir / "sentence-transformers"
        self.model_name = model_name
        self.dimension = EMBEDDING_DIM
        self._model = None
        self._backend = "local_hashed_tfidf"
        self._attempted_minilm = False
        self._lock = threading.Lock()

    @property
    def backend_name(self) -> str:
        return self._backend

    def is_minilm_cached(self) -> bool:
        if not self.models_dir.exists():
            return False
        return any(self.models_dir.rglob("config.json"))

    def _try_load_minilm(self) -> None:
        if self._attempted_minilm:
            return
        self._attempted_minilm = True
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            logger.info("sentence-transformers not installed; using local 384-dim hashed embeddings.")
            return

        # Only auto-load if cached locally so startup never hangs offline
        if not self.is_minilm_cached():
            logger.info("MiniLM model not cached yet at %s; using fast local fallback.", self.models_dir)
            return

        try:
            self.models_dir.mkdir(parents=True, exist_ok=True)
            self._model = SentenceTransformer(
                self.model_name,
                cache_folder=str(self.models_dir),
                device="cpu",
                local_files_only=True,
            )
            self._backend = "minilm_all_minilm_l6_v2"
            logger.info("Loaded local SentenceTransformer model: %s", self.model_name)
        except Exception as exc:
            logger.warning("Failed to load cached MiniLM model (%s); using fallback.", exc)
            self._model = None
            self._backend = "local_hashed_tfidf"

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)

        with self._lock:
            self._try_load_minilm()
            if self._model is not None:
                vecs = self._model.encode(
                    texts,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
                return np.asarray(vecs, dtype=np.float32)

        arr = np.vstack([_hashed_embed_one(t, self.dimension) for t in texts])
        return np.asarray(arr, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query])[0]

    def cosine_similarity(self, text_a: str, text_b: str) -> float:
        vecs = self.embed_texts([text_a, text_b])
        score = float(np.dot(vecs[0], vecs[1]))
        return max(0.0, min(1.0, score))
