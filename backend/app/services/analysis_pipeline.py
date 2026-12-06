"""Unified TRUSTX AI detection, graph, burst, and explainable scoring orchestration."""

from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
import uuid

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.behavior_analyzer import BehaviorRiskModel, extract_reviewer_features
from app.ml.burst_intelligence import analyze_product_bursts
from app.ml.network_intelligence import build_review_mafia_graph
from app.ml.preprocess import compute_content_hash
from app.ml.sentiment import analyze_rating_sentiment
from app.ml.similarity_engine import SemanticSimilarityEngine
from app.ml.text_classifier import BaselineTextClassifier
from app.ml.trust_engine import (
    DEFAULT_SIGNAL_WEIGHTS,
    compute_explainable_risk,
    compute_product_trust_score,
)
from app.models import (
    BehaviourMetric,
    FraudCluster,
    ModelVersion,
    Product,
    Review,
    ReviewAnalysis,
    Reviewer,
    SimilarityResult,
)

settings = get_settings()

# Runtime-adjustable signal weights (can be updated via Admin Settings)
ACTIVE_WEIGHTS: dict[str, float] = dict(DEFAULT_SIGNAL_WEIGHTS)


class EngineRegistry:
    """Lazy-cached holder for ML models to keep memory footprint minimal."""

    def __init__(self) -> None:
        self.text_model = BaselineTextClassifier()
        self.behavior_model = BehaviorRiskModel()
        self.similarity_engine = SemanticSimilarityEngine(model_name=settings.embedding_model)
        self._loaded = False

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        text_path = settings.artifacts_dir / "text_model_bundle.joblib"
        beh_path = settings.artifacts_dir / "behavior_model_bundle.joblib"
        self.text_model.load(text_path)
        self.behavior_model.load(beh_path)
        self._loaded = True

    def reload(self) -> None:
        self._loaded = False
        self.ensure_loaded()


@lru_cache
def get_engine_registry() -> EngineRegistry:
    reg = EngineRegistry()
    reg.ensure_loaded()
    return reg


def _heuristic_text_fallback(text: str) -> tuple[float, bool]:
    """Fallback scorer used ONLY if no trained text artifact exists yet."""
    lowered = text.lower()
    promo_markers = [
        "best product ever",
        "must buy",
        "life changing",
        "five stars",
        "100% recommend",
        "changed my life",
        "amazing quality buy now",
        "highly recommend everyone",
    ]
    hits = sum(1 for m in promo_markers if m in lowered)
    exclamations = text.count("!")
    score = min(0.85, 0.15 + hits * 0.22 + min(0.20, exclamations * 0.04))
    return round(score, 4), False


def quick_analyze_text(
    *,
    content: str,
    rating: int,
    title: str = "",
    reviewer_frequency_per_day: float = 0.2,
    account_age_days: int = 180,
    corpus_texts: list[str] | None = None,
    corpus_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Run all available signals on an ad-hoc review without mutating the database."""
    reg = get_engine_registry()

    if reg.text_model.vectorizer is not None:
        t_pred = reg.text_model.predict(f"{title} {content}".strip())
        text_score = t_pred.suspicious_probability
        text_calibrated = t_pred.is_calibrated
        top_terms = t_pred.top_contributing_terms
    else:
        text_score, text_calibrated = _heuristic_text_fallback(content)
        top_terms = []

    sent = analyze_rating_sentiment(content, rating, title)

    sim_score = 0.0
    matched: list[dict[str, Any]] = []
    if corpus_texts and corpus_ids:
        sim_score, matched = reg.similarity_engine.match_against_corpus(
            content, corpus_texts, corpus_ids, top_k=5
        )

    # Single-review behavior estimate
    beh_df = pd.DataFrame(
        [
            {
                "review_frequency_per_day": reviewer_frequency_per_day,
                "rating_entropy": 0.0 if reviewer_frequency_per_day > 2 else 1.2,
                "extreme_rating_ratio": 1.0 if rating in (1, 5) else 0.0,
                "avg_review_length": float(len(content)),
                "length_variance": 0.0,
                "duplicate_ratio": 1.0 if sim_score >= 0.90 else 0.0,
                "min_inter_review_minutes": 5.0 if reviewer_frequency_per_day >= 3 else 720.0,
                "burst_participation_count": 0,
                "account_age_days": account_age_days,
            }
        ]
    )
    beh_score = float(reg.behavior_model.score_features(beh_df)[0])

    assessment = compute_explainable_risk(
        text_score=text_score,
        text_calibrated=text_calibrated,
        similarity_score=sim_score,
        behavior_score=beh_score,
        rating_sentiment_mismatch=sent.mismatch_score,
        temporal_burst_score=0.0,
        network_cluster_score=0.0,
        weights=ACTIVE_WEIGHTS,
        extra_evidence=[sent.explanation] if sent.is_major_inconsistency else None,
    )

    return {
        "verdict": assessment.verdict,
        "composite_risk_score": assessment.composite_risk_score,
        "score_type": "heuristic_multi_signal_index",
        "text_model_score": text_score,
        "text_score_calibrated": text_calibrated,
        "similarity_score": sim_score,
        "behavior_score": round(beh_score, 4),
        "sentiment_polarity": sent.sentiment_polarity,
        "rating_sentiment_mismatch": sent.mismatch_score,
        "temporal_burst_score": 0.0,
        "network_cluster_score": 0.0,
        "signal_contributions": assessment.signal_contributions,
        "evidence_summary": assessment.evidence_summary,
        "matched_similar_reviews": matched,
        "top_terms": top_terms,
    }


def recompute_full_corpus_intelligence(db: Session, include_demo: bool = True) -> dict[str, Any]:
    """Recompute similarity, behavior, burst, network clusters, and trust scores across stored reviews."""
    reg = get_engine_registry()

    stmt = select(Review)
    if not include_demo:
        stmt = stmt.where(Review.is_synthetic_demo.is_(False))
    reviews = list(db.scalars(stmt).all())
    if not reviews:
        return {"reviews_analyzed": 0, "clusters_detected": 0, "similarity_pairs": 0}

    products_map = {p.id: p for p in db.scalars(select(Product)).all()}
    reviewers_map = {r.id: r for r in db.scalars(select(Reviewer)).all()}
    active_text_mv = db.scalar(
        select(ModelVersion).where(ModelVersion.model_name == "baseline_tfidf_logreg", ModelVersion.is_active.is_(True))
    )

    rows = []
    for r in reviews:
        prod = products_map.get(r.product_id)
        rev = reviewers_map.get(r.reviewer_id)
        rows.append(
            {
                "review_id": str(r.id),
                "product_id": str(r.product_id),
                "product_name": prod.name if prod else str(r.product_id),
                "reviewer_id": str(r.reviewer_id),
                "reviewer_name": rev.display_name if rev else str(r.reviewer_id),
                "rating": r.rating,
                "title": r.title,
                "content": r.content,
                "review_timestamp": r.review_timestamp,
                "is_synthetic_demo": r.is_synthetic_demo,
            }
        )
    df = pd.DataFrame(rows)

    # 1. Semantic similarity pairs across corpus (limit N<=400 per pass for 4GB RAM safety)
    texts = df["content"].tolist()
    sim_pairs = reg.similarity_engine.find_similar_pairs(texts)
    max_sim_by_review: dict[str, float] = {str(r.id): 0.0 for r in reviews}

    # Clear & refresh SimilarityResult for evaluated IDs
    existing_pairs = {
        (str(sr.review_a_id), str(sr.review_b_id)): sr
        for sr in db.scalars(select(SimilarityResult)).all()
    }
    new_sim_count = 0
    for sp in sim_pairs:
        id_a = uuid.UUID(str(df.iloc[sp.index_a]["review_id"]))
        id_b = uuid.UUID(str(df.iloc[sp.index_b]["review_id"]))
        a_str, b_str = sorted((str(id_a), str(id_b)))
        max_sim_by_review[a_str] = max(max_sim_by_review[a_str], sp.cosine_similarity)
        max_sim_by_review[b_str] = max(max_sim_by_review[b_str], sp.cosine_similarity)

        if (a_str, b_str) not in existing_pairs:
            db.add(
                SimilarityResult(
                    review_a_id=uuid.UUID(a_str),
                    review_b_id=uuid.UUID(b_str),
                    cosine_similarity=sp.cosine_similarity,
                    is_exact_duplicate=sp.is_exact_duplicate,
                    match_type=sp.match_type,
                )
            )
            new_sim_count += 1

    # 2. Temporal burst intelligence per product
    burst_scores_by_review: dict[str, float] = {}
    burst_result_by_product: dict[str, Any] = {}
    burst_counts_by_reviewer: dict[str, int] = {}
    for prod_id_str in df["product_id"].unique():
        bres = analyze_product_bursts(df, prod_id_str)
        burst_result_by_product[prod_id_str] = bres
        burst_scores_by_review.update(bres.review_burst_scores)
        for rid, bscore in bres.review_burst_scores.items():
            if bscore >= 0.55:
                rev_id = df.loc[df["review_id"] == rid, "reviewer_id"].iloc[0]
                burst_counts_by_reviewer[rev_id] = burst_counts_by_reviewer.get(rev_id, 0) + 1

    # 3. Reviewer behavioral analysis & XGBoost scoring
    account_age_map = {str(r.id): r.account_age_days for r in reviewers_map.values()}
    beh_df = extract_reviewer_features(df, account_age_map=account_age_map, burst_counts_map=burst_counts_by_reviewer)
    beh_scores = reg.behavior_model.score_features(beh_df)
    beh_score_by_reviewer: dict[str, float] = {}

    for idx, brow in beh_df.iterrows():
        rev_uuid = uuid.UUID(str(brow["reviewer_id"]))
        bscore = round(float(beh_scores[idx]), 4)
        beh_score_by_reviewer[str(brow["reviewer_id"])] = bscore

        existing_bm = db.scalar(select(BehaviourMetric).where(BehaviourMetric.reviewer_id == rev_uuid))
        if existing_bm is None:
            existing_bm = BehaviourMetric(reviewer_id=rev_uuid)
            db.add(existing_bm)
        existing_bm.review_frequency_per_day = float(brow["review_frequency_per_day"])
        existing_bm.rating_entropy = float(brow["rating_entropy"])
        existing_bm.extreme_rating_ratio = float(brow["extreme_rating_ratio"])
        existing_bm.avg_review_length = float(brow["avg_review_length"])
        existing_bm.length_variance = float(brow["length_variance"])
        existing_bm.duplicate_ratio = float(brow["duplicate_ratio"])
        existing_bm.min_inter_review_minutes = float(brow["min_inter_review_minutes"])
        existing_bm.burst_participation_count = int(brow["burst_participation_count"])
        existing_bm.xgboost_behavior_score = bscore
        existing_bm.anomaly_flags = list(brow["anomaly_flags"])
        existing_bm.computed_at = datetime.now(timezone.utc)

        rev_obj = reviewers_map.get(rev_uuid)
        if rev_obj is not None:
            rev_sub = df[df["reviewer_id"] == str(rev_uuid)]
            rev_obj.total_reviews = int(len(rev_sub))
            rev_obj.average_rating = round(float(rev_sub["rating"].mean()), 2)
            rev_obj.risk_indicator = round(bscore * 100.0, 2)

    # 4. NetworkX Review Mafia graph & cluster detection
    _, detected_clusters = build_review_mafia_graph(df, sim_pairs)
    cluster_score_by_review: dict[str, float] = {}
    clusters_by_product: dict[str, int] = {}

    # Upsert clusters cleanly
    for clu in detected_clusters:
        norm_risk = clu.cluster_risk_score / 100.0
        for rid in clu.review_ids:
            cluster_score_by_review[rid] = max(cluster_score_by_review.get(rid, 0.0), norm_risk)
        for pid in clu.product_ids:
            clusters_by_product[pid] = clusters_by_product.get(pid, 0) + 1

        existing_clu = db.scalar(select(FraudCluster).where(FraudCluster.cluster_code == clu.cluster_code))
        if existing_clu is None:
            existing_clu = FraudCluster(cluster_code=clu.cluster_code)
            db.add(existing_clu)
        existing_clu.cluster_type = clu.cluster_type
        existing_clu.reviewer_ids = clu.reviewer_ids
        existing_clu.product_ids = clu.product_ids
        existing_clu.review_ids = clu.review_ids
        existing_clu.edge_count = clu.edge_count
        existing_clu.density = clu.density
        existing_clu.avg_similarity = clu.avg_similarity
        existing_clu.cluster_risk_score = clu.cluster_risk_score
        existing_clu.evidence = clu.evidence
        existing_clu.is_synthetic_demo = any(
            df.loc[df["review_id"].isin(clu.review_ids), "is_synthetic_demo"].tolist()
        )

    # 5. Per-review Explainable Trust Assessment & Product Trust Score updates
    risk_by_product: dict[str, list[float]] = {}
    for r in reviews:
        rid_str = str(r.id)
        pid_str = str(r.product_id)
        rev_str = str(r.reviewer_id)

        if reg.text_model.vectorizer is not None:
            t_pred = reg.text_model.predict(f"{r.title} {r.content}".strip())
            t_score = t_pred.suspicious_probability
            t_cal = t_pred.is_calibrated
        else:
            t_score, t_cal = _heuristic_text_fallback(r.content)

        sent = analyze_rating_sentiment(r.content, r.rating, r.title)
        sim_score = max_sim_by_review.get(rid_str, 0.0)
        beh_score = beh_score_by_reviewer.get(rev_str, 0.0)
        burst_score = burst_scores_by_review.get(rid_str, 0.0)
        net_score = cluster_score_by_review.get(rid_str, 0.0)

        extra = [sent.explanation] if sent.is_major_inconsistency else []
        assessment = compute_explainable_risk(
            text_score=t_score,
            text_calibrated=t_cal,
            similarity_score=sim_score,
            behavior_score=beh_score,
            rating_sentiment_mismatch=sent.mismatch_score,
            temporal_burst_score=burst_score,
            network_cluster_score=net_score,
            weights=ACTIVE_WEIGHTS,
            extra_evidence=extra,
        )

        existing_ra = db.scalar(select(ReviewAnalysis).where(ReviewAnalysis.review_id == r.id))
        if existing_ra is None:
            existing_ra = ReviewAnalysis(review_id=r.id)
            db.add(existing_ra)
        existing_ra.text_model_score = t_score
        existing_ra.text_score_calibrated = t_cal
        existing_ra.similarity_score = sim_score
        existing_ra.behavior_score = beh_score
        existing_ra.sentiment_polarity = sent.sentiment_polarity
        existing_ra.rating_sentiment_mismatch = sent.mismatch_score
        existing_ra.temporal_burst_score = burst_score
        existing_ra.network_cluster_score = net_score
        existing_ra.composite_risk_score = assessment.composite_risk_score
        existing_ra.verdict = assessment.verdict
        existing_ra.signal_contributions = {"signals": assessment.signal_contributions}
        existing_ra.evidence_summary = assessment.evidence_summary
        existing_ra.model_version_id = active_text_mv.id if active_text_mv else None
        existing_ra.analyzed_at = datetime.now(timezone.utc)

        risk_by_product.setdefault(pid_str, []).append(assessment.composite_risk_score)

    for pid_str, prod_obj in products_map.items():
        pid_uuid_str = str(pid_str)
        sub = df[df["product_id"] == pid_uuid_str]
        if sub.empty:
            continue
        bres = burst_result_by_product.get(pid_uuid_str)
        max_b = bres.max_burst_score if bres else 0.0
        prod_obj.review_count = int(len(sub))
        prod_obj.average_rating = round(float(sub["rating"].mean()), 2)
        prod_obj.burst_status = bres.burst_status if bres else "normal"
        prod_obj.trust_score = compute_product_trust_score(
            risk_by_product.get(pid_uuid_str, []),
            max_burst_score=max_b,
            cluster_count=clusters_by_product.get(pid_uuid_str, 0),
        )

    db.commit()
    return {
        "reviews_analyzed": len(reviews),
        "clusters_detected": len(detected_clusters),
        "similarity_pairs_added": new_sim_count,
    }
