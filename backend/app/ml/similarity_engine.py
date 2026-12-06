"""Semantic similarity & near-duplicate detection using all-MiniLM-L6-v2."""

from dataclasses import dataclass
import logging
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.ml.preprocess import compute_content_hash, normalize_text

logger = logging.getLogger(__name__)

NEAR_DUPLICATE_THRESHOLD = 0.88
SEMANTIC_TEMPLATE_THRESHOLD = 0.78


@dataclass
class SimilarityPair:
    index_a: int
    index_b: int
    cosine_similarity: float
    is_exact_duplicate: bool
    match_type: str  # exact | near_duplicate | semantic_template


class SemanticSimilarityEngine:
    """Encodes reviews with SentenceTransformers (all-MiniLM-L6-v2) and computes cosine similarity."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model: Any = None
        self._load_attempted: bool = False
        self.active_backend: str = "uninitialized"

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if self._load_attempted:
            return False
        self._load_attempted = True
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, device="cpu")
            self.active_backend = f"sentence-transformers:{self.model_name}"
            return True
        except Exception as exc:
            logger.warning("SentenceTransformer %s unavailable (%s); using TF-IDF cosine fallback.", self.model_name, exc)
            self.active_backend = "tfidf-cosine-fallback"
            return False

    def encode(self, texts: list[str]) -> np.ndarray:
        """Return L2-normalized embedding matrix of shape (N, D)."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)

        cleaned = [normalize_text(t) or "empty" for t in texts]
        if self._ensure_model():
            emb = self._model.encode(
                cleaned,
                batch_size=32,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return np.asarray(emb, dtype=np.float32)

        vec = TfidfVectorizer(ngram_range=(1, 2), max_features=4096)
        mat = vec.fit_transform(cleaned).toarray().astype(np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return mat / norms

    def compute_similarity_matrix(self, texts: list[str]) -> np.ndarray:
        if len(texts) == 0:
            return np.zeros((0, 0), dtype=np.float32)
        if len(texts) == 1:
            return np.ones((1, 1), dtype=np.float32)
        emb = self.encode(texts)
        sim = np.clip(cosine_similarity(emb), -1.0, 1.0)
        return sim

    def find_similar_pairs(
        self,
        texts: list[str],
        threshold: float = SEMANTIC_TEMPLATE_THRESHOLD,
    ) -> list[SimilarityPair]:
        """Identify exact duplicates, near-duplicates, and semantic templates."""
        n = len(texts)
        if n < 2:
            return []

        hashes = [compute_content_hash(t) for t in texts]
        sim_matrix = self.compute_similarity_matrix(texts)
        pairs: list[SimilarityPair] = []

        for i in range(n):
            for j in range(i + 1, n):
                is_exact = hashes[i] == hashes[j]
                cos_val = float(sim_matrix[i, j])
                if is_exact:
                    cos_val = max(cos_val, 1.0)
                    match_type = "exact"
                elif cos_val >= NEAR_DUPLICATE_THRESHOLD:
                    match_type = "near_duplicate"
                elif cos_val >= threshold:
                    match_type = "semantic_template"
                else:
                    continue

                pairs.append(
                    SimilarityPair(
                        index_a=i,
                        index_b=j,
                        cosine_similarity=round(cos_val, 4),
                        is_exact_duplicate=is_exact,
                        match_type=match_type,
                    )
                )
        pairs.sort(key=lambda p: p.cosine_similarity, reverse=True)
        return pairs

    def match_against_corpus(
        self,
        query_text: str,
        corpus_texts: list[str],
        corpus_ids: list[str],
        threshold: float = SEMANTIC_TEMPLATE_THRESHOLD,
        top_k: int = 5,
    ) -> tuple[float, list[dict[str, Any]]]:
        """Compute max similarity of a query review against existing corpus reviews."""
        if not corpus_texts:
            return 0.0, []

        query_hash = compute_content_hash(query_text)
        all_texts = [query_text] + corpus_texts
        emb = self.encode(all_texts)
        query_vec = emb[0:1]
        corpus_vecs = emb[1:]
        sims = cosine_similarity(query_vec, corpus_vecs)[0]

        matches: list[dict[str, Any]] = []
        max_sim = 0.0
        for idx, sim_val in enumerate(sims):
            corpus_hash = compute_content_hash(corpus_texts[idx])
            is_exact = query_hash == corpus_hash
            score = 1.0 if is_exact else float(max(0.0, min(1.0, sim_val)))
            if score > max_sim:
                max_sim = score
            if is_exact or score >= threshold:
                match_type = (
                    "exact"
                    if is_exact
                    else ("near_duplicate" if score >= NEAR_DUPLICATE_THRESHOLD else "semantic_template")
                )
                matches.append(
                    {
                        "review_id": corpus_ids[idx],
                        "cosine_similarity": round(score, 4),
                        "is_exact_duplicate": is_exact,
                        "match_type": match_type,
                        "snippet": corpus_texts[idx][:160],
                    }
                )

        matches.sort(key=lambda m: m["cosine_similarity"], reverse=True)
        return round(max_sim, 4), matches[:top_k]
