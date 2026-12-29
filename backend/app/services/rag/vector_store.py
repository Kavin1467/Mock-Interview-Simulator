"""Local FAISS vector store (IndexIDMap2 over IndexFlatIP) with NumPy fallback."""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

try:
    import faiss

    _HAS_FAISS = True
except ImportError:
    faiss = None
    _HAS_FAISS = False


class LocalVectorStore:
    """Persists normalized 384-dim embeddings locally in %APPDATA%\\...\\vector_store\\."""

    def __init__(self, store_dir: Path, dimension: int = 384) -> None:
        self.store_dir = store_dir
        self.dimension = dimension
        self.index_path = store_dir / "knowledge.faiss"
        self.meta_path = store_dir / "id_map.json"
        self.fallback_path = store_dir / "vectors_fallback.npz"
        self._lock = threading.Lock()
        self._backend = "faiss" if _HAS_FAISS else "numpy"
        self._next_id = 1
        self._chunk_to_vid: dict[str, int] = {}
        self._vid_to_chunk: dict[int, str] = {}
        self._index = None
        self._fallback_vectors: dict[int, np.ndarray] = {}

        self.store_dir.mkdir(parents=True, exist_ok=True)
        self._load()

    @property
    def backend_name(self) -> str:
        return self._backend

    def _new_faiss_index(self):
        base = faiss.IndexFlatIP(self.dimension)
        return faiss.IndexIDMap2(base)

    def _load(self) -> None:
        with self._lock:
            if self.meta_path.exists():
                try:
                    meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
                    self._next_id = int(meta.get("next_id", 1))
                    self._chunk_to_vid = {str(k): int(v) for k, v in meta.get("chunk_to_vid", {}).items()}
                    self._vid_to_chunk = {v: k for k, v in self._chunk_to_vid.items()}
                except Exception as exc:
                    logger.warning("Corrupt vector id_map.json (%s); starting fresh.", exc)
                    self._reset_memory()

            if _HAS_FAISS:
                if self.index_path.exists():
                    try:
                        loaded = faiss.read_index(str(self.index_path))
                        if loaded.d == self.dimension:
                            self._index = loaded
                            return
                    except Exception as exc:
                        logger.warning("Failed to load FAISS index (%s); rebuilding empty index.", exc)
                self._index = self._new_faiss_index()
            else:
                self._fallback_vectors = {}
                if self.fallback_path.exists():
                    try:
                        npz = np.load(self.fallback_path)
                        ids = npz["ids"]
                        mat = npz["vectors"]
                        for vid, vec in zip(ids.tolist(), mat):
                            self._fallback_vectors[int(vid)] = vec.astype(np.float32)
                    except Exception as exc:
                        logger.warning("Failed to load fallback vectors (%s).", exc)

    def _reset_memory(self) -> None:
        self._next_id = 1
        self._chunk_to_vid = {}
        self._vid_to_chunk = {}
        self._fallback_vectors = {}
        if _HAS_FAISS:
            self._index = self._new_faiss_index()

    def _save_locked(self) -> None:
        self.store_dir.mkdir(parents=True, exist_ok=True)
        meta = {
            "next_id": self._next_id,
            "dimension": self.dimension,
            "backend": self._backend,
            "chunk_to_vid": self._chunk_to_vid,
        }
        self.meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        if _HAS_FAISS and self._index is not None:
            faiss.write_index(self._index, str(self.index_path))
        else:
            if self._fallback_vectors:
                ids = np.array(list(self._fallback_vectors.keys()), dtype=np.int64)
                mat = np.vstack([self._fallback_vectors[i] for i in ids.tolist()]).astype(np.float32)
            else:
                ids = np.zeros((0,), dtype=np.int64)
                mat = np.zeros((0, self.dimension), dtype=np.float32)
            np.savez(self.fallback_path, ids=ids, vectors=mat)

    def add_vectors(self, chunk_ids: list[str], vectors: np.ndarray) -> list[int]:
        """Insert L2-normalized vectors and return assigned integer FAISS IDs."""
        if not chunk_ids:
            return []
        mat = np.asarray(vectors, dtype=np.float32)
        if mat.shape != (len(chunk_ids), self.dimension):
            raise ValueError(f"Expected vectors shape {(len(chunk_ids), self.dimension)}, got {mat.shape}")

        with self._lock:
            assigned_ids: list[int] = []
            existing_to_remove: list[int] = []
            for cid in chunk_ids:
                if cid in self._chunk_to_vid:
                    existing_to_remove.append(self._chunk_to_vid.pop(cid))
                vid = self._next_id
                self._next_id += 1
                self._chunk_to_vid[cid] = vid
                self._vid_to_chunk[vid] = cid
                assigned_ids.append(vid)

            for old_vid in existing_to_remove:
                self._vid_to_chunk.pop(old_vid, None)
                self._fallback_vectors.pop(old_vid, None)

            if _HAS_FAISS and self._index is not None:
                if existing_to_remove:
                    rem_arr = np.array(existing_to_remove, dtype=np.int64)
                    self._index.remove_ids(rem_arr)
                id_arr = np.array(assigned_ids, dtype=np.int64)
                self._index.add_with_ids(mat, id_arr)
            else:
                for vid, vec in zip(assigned_ids, mat):
                    self._fallback_vectors[vid] = vec

            self._save_locked()
            return assigned_ids

    def remove_chunk_ids(self, chunk_ids: list[str]) -> int:
        if not chunk_ids:
            return 0
        with self._lock:
            vids: list[int] = []
            for cid in chunk_ids:
                vid = self._chunk_to_vid.pop(cid, None)
                if vid is not None:
                    self._vid_to_chunk.pop(vid, None)
                    self._fallback_vectors.pop(vid, None)
                    vids.append(vid)
            if not vids:
                return 0
            if _HAS_FAISS and self._index is not None:
                self._index.remove_ids(np.array(vids, dtype=np.int64))
            self._save_locked()
            return len(vids)

    def clear_and_replace(self, chunk_ids: list[str], vectors: np.ndarray) -> list[int]:
        with self._lock:
            self._reset_memory()
            self._save_locked()
        return self.add_vectors(chunk_ids, vectors)

    def search(
        self,
        query_vector: np.ndarray,
        *,
        top_k: int = 5,
        allowed_chunk_ids: set[str] | None = None,
    ) -> list[tuple[str, float]]:
        """Return [(chunk_id, cosine_score)] ordered descending."""
        q = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        if q.shape[1] != self.dimension:
            raise ValueError(f"Query vector dim mismatch: {q.shape[1]} vs {self.dimension}")

        with self._lock:
            total = len(self._chunk_to_vid)
            if total == 0:
                return []

            search_k = total if allowed_chunk_ids is not None else min(top_k, total)
            hits: list[tuple[str, float]] = []

            if _HAS_FAISS and self._index is not None:
                scores, ids = self._index.search(q, search_k)
                for score, vid in zip(scores[0].tolist(), ids[0].tolist()):
                    if vid == -1:
                        continue
                    cid = self._vid_to_chunk.get(vid)
                    if not cid:
                        continue
                    if allowed_chunk_ids is not None and cid not in allowed_chunk_ids:
                        continue
                    hits.append((cid, max(0.0, min(1.0, float(score)))))
                    if len(hits) >= top_k:
                        break
            else:
                q_flat = q[0]
                scored: list[tuple[str, float]] = []
                for vid, vec in self._fallback_vectors.items():
                    cid = self._vid_to_chunk.get(vid)
                    if not cid:
                        continue
                    if allowed_chunk_ids is not None and cid not in allowed_chunk_ids:
                        continue
                    score = float(np.dot(q_flat, vec))
                    scored.append((cid, max(0.0, min(1.0, score))))
                scored.sort(key=lambda item: item[1], reverse=True)
                hits = scored[:top_k]

            return hits

    def stats(self) -> dict[str, Any]:
        with self._lock:
            index_size = 0
            if _HAS_FAISS and self.index_path.exists():
                index_size = self.index_path.stat().st_size
            elif self.fallback_path.exists():
                index_size = self.fallback_path.stat().st_size
            return {
                "backend": self._backend,
                "dimension": self.dimension,
                "vector_count": len(self._chunk_to_vid),
                "index_size_bytes": index_size,
            }
