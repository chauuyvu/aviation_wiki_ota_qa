"""
Stage B1: Multilingual Dense Embedding, BM25 Lexical Index & Hybrid Vector Store.

Implements:
  - DenseEmbedder: wraps HuggingFace SentenceTransformers (default:
    'intfloat/multilingual-e5-small', 384-dim, fast on CPU, strong Vietnamese support)
    with E5 query/passage prefix handling and SHA-256 disk caching in .cache/.
  - BM25Index: Vietnamese-preserving tokenizer + BM25Okapi scoring with min-max
    normalization inside any pruned candidate set V_cand (Eq. 2).
  - HybridVectorStore: combines L2-normalized dense cosine similarity with
    normalized BM25: Score(q, v) = alpha * Dense(q, v) + (1 - alpha) * BM25_norm(q, v).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from rank_bm25 import BM25Okapi

DEFAULT_EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache"

_TOKEN_RE = re.compile(r"[^\W_]+", flags=re.UNICODE)


def tokenize_vi(text: str) -> list[str]:
    """Accent-preserving lowercase tokenizer for Vietnamese & English aviation text."""
    return _TOKEN_RE.findall(text.lower())


class DenseEmbedder:
    """Multilingual dense bi-encoder with automatic E5 prefixes and disk caching."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        cache_dir: Path | str = CACHE_DIR,
        device: Optional[str] = None,
    ) -> None:
        self.model_name = model_name
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.device = device
        self._model = None
        self._uses_e5_prefix = "e5" in model_name.lower()

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, device=self.device)
        return self._model

    def _cache_key(self, texts: Sequence[str], prefix: str) -> Path:
        h = hashlib.sha256()
        h.update(self.model_name.encode("utf-8"))
        h.update(prefix.encode("utf-8"))
        for t in texts:
            h.update(b"\x00")
            h.update(t.encode("utf-8"))
        safe_model = re.sub(r"[^a-zA-Z0-9_-]+", "_", self.model_name)
        return self.cache_dir / f"emb_{safe_model}_{h.hexdigest()[:16]}.npy"

    def encode_passages(self, texts: Sequence[str], use_cache: bool = True, batch_size: int = 32) -> np.ndarray:
        """Encode corpus documents into L2-normalized float32 matrix [N, D]."""
        prefix = "passage: " if self._uses_e5_prefix else ""
        cache_path = self._cache_key(texts, prefix)
        if use_cache and cache_path.exists():
            arr = np.load(cache_path)
            if arr.shape[0] == len(texts):
                return arr.astype(np.float32, copy=False)

        model = self._load_model()
        prefixed = [f"{prefix}{t}" for t in texts]
        embs = model.encode(
            prefixed,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        ).astype(np.float32)

        if use_cache:
            np.save(cache_path, embs)
        return embs

    def encode_query(self, query: str) -> np.ndarray:
        """Encode a single user query into an L2-normalized float32 vector [D]."""
        prefix = "query: " if self._uses_e5_prefix else ""
        model = self._load_model()
        vec = model.encode(
            [f"{prefix}{query}"],
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )[0]
        return vec.astype(np.float32)


class BM25Index:
    """BM25Okapi lexical retriever with subset min-max normalization."""

    def __init__(self, texts: Sequence[str]) -> None:
        self.tokenized_corpus: list[list[str]] = [tokenize_vi(t) for t in texts]
        self.bm25 = BM25Okapi(self.tokenized_corpus)

    def raw_scores(self, query: str) -> np.ndarray:
        q_tokens = tokenize_vi(query)
        if not q_tokens:
            return np.zeros(len(self.tokenized_corpus), dtype=np.float32)
        return np.asarray(self.bm25.get_scores(q_tokens), dtype=np.float32)

    @staticmethod
    def normalize_scores(scores: np.ndarray) -> np.ndarray:
        """Min-max normalize BM25 scores to [0, 1] within the active candidate set."""
        if scores.size == 0:
            return scores
        lo = float(np.min(scores))
        hi = float(np.max(scores))
        if hi - lo < 1e-9:
            return np.zeros_like(scores, dtype=np.float32)
        return ((scores - lo) / (hi - lo)).astype(np.float32)


class HybridVectorStore:
    """
    In-memory NumPy dense + BM25 hybrid index supporting deterministic candidate
    masking V_cand (compatible with pgvector metadata-filtered search semantics).
    """

    def __init__(
        self,
        doc_ids: Sequence[str],
        texts: Sequence[str],
        embedder: DenseEmbedder,
        use_cache: bool = True,
    ) -> None:
        if len(doc_ids) != len(texts):
            raise ValueError("doc_ids and texts must have equal length")
        self.doc_ids: list[str] = list(doc_ids)
        self.id_to_idx: dict[str, int] = {did: i for i, did in enumerate(self.doc_ids)}
        self.texts: list[str] = list(texts)
        self.embedder = embedder
        self.dense_matrix: np.ndarray = embedder.encode_passages(self.texts, use_cache=use_cache)
        self.bm25 = BM25Index(self.texts)

    def get_embedding(self, doc_id: str) -> np.ndarray:
        return self.dense_matrix[self.id_to_idx[doc_id]]

    def score_candidates(
        self,
        query: str,
        candidate_indices: Optional[Sequence[int]] = None,
        alpha: float = 0.70,
        query_vec: Optional[np.ndarray] = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Compute Equation (2) hybrid scores over candidate_indices (or full corpus):
          Score(q, v) = alpha * cos(e_q, e_v) + (1 - alpha) * BM25_norm(q, c_v)

        Returns (indices, hybrid_scores, dense_scores, bm25_norm_scores).
        """
        if candidate_indices is None:
            idx_arr = np.arange(len(self.doc_ids), dtype=np.int64)
        else:
            idx_arr = np.asarray(candidate_indices, dtype=np.int64)

        if idx_arr.size == 0:
            empty = np.zeros(0, dtype=np.float32)
            return idx_arr, empty, empty, empty

        # Dense cosine similarity (vectors are L2-normalized -> dot product = cosine)
        if alpha > 0.0:
            q_vec = query_vec if query_vec is not None else self.embedder.encode_query(query)
            dense_scores = np.clip(self.dense_matrix[idx_arr] @ q_vec, 0.0, 1.0).astype(np.float32)
        else:
            dense_scores = np.zeros(idx_arr.size, dtype=np.float32)

        # BM25 lexical relevance normalized within candidate subset
        if alpha < 1.0:
            bm25_all = self.bm25.raw_scores(query)
            bm25_sub = bm25_all[idx_arr]
            bm25_norm = BM25Index.normalize_scores(bm25_sub)
        else:
            bm25_norm = np.zeros(idx_arr.size, dtype=np.float32)

        # Equal-scale convex combination: min-max normalize dense within V_cand when mixing with BM25
        # so narrow E5 cosine bands [0.78, 0.92] are not overpowered by [0, 1] BM25 spread.
        if 0.0 < alpha < 1.0 and idx_arr.size > 1:
            dense_norm = BM25Index.normalize_scores(dense_scores)
            hybrid = (alpha * dense_norm + (1.0 - alpha) * bm25_norm).astype(np.float32)
        elif alpha >= 1.0:
            hybrid = dense_scores
        else:
            hybrid = bm25_norm
        return idx_arr, hybrid, dense_scores, bm25_norm

    def search(
        self,
        query: str,
        top_k: int = 5,
        candidate_indices: Optional[Sequence[int]] = None,
        alpha: float = 0.70,
        query_vec: Optional[np.ndarray] = None,
    ) -> list[tuple[str, float, float, float]]:
        """Return top_k tuples of (doc_id, hybrid_score, dense_score, bm25_norm_score)."""
        idx_arr, hybrid, dense_s, bm25_s = self.score_candidates(
            query=query,
            candidate_indices=candidate_indices,
            alpha=alpha,
            query_vec=query_vec,
        )
        if idx_arr.size == 0:
            return []
        order = np.argsort(hybrid)[::-1][:top_k]
        return [
            (
                self.doc_ids[int(idx_arr[i])],
                float(hybrid[i]),
                float(dense_s[i]),
                float(bm25_s[i]),
            )
            for i in order
        ]
