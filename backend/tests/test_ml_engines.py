"""Unit & integration tests for TRUSTX AI ML pipelines, similarity, behavior, NetworkX & burst engines."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from app.ml.ai_investigator import _deterministic_investigation_brief
from app.ml.behavior_analyzer import BehaviorRiskModel, extract_reviewer_features
from app.ml.burst_intelligence import analyze_product_bursts
from app.ml.network_intelligence import build_review_mafia_graph
from app.ml.preprocess import (
    compute_content_hash,
    inspect_dataframe,
    preprocess_reviews_df,
    reviewer_aware_split,
    time_aware_split,
)
from app.ml.sentiment import analyze_rating_sentiment
from app.ml.similarity_engine import SemanticSimilarityEngine, SimilarityPair
from app.ml.text_classifier import BaselineTextClassifier
from app.ml.trust_engine import compute_explainable_risk, compute_product_trust_score
from app.services.demo_seed import build_benchmark_training_dataframe


def test_dedup_and_leakage_free_splits():
    df = build_benchmark_training_dataframe()
    dup_row = df.iloc[0:1].copy()
    df_with_dup = pd.concat([df, dup_row], ignore_index=True)

    report = inspect_dataframe(df_with_dup)
    assert report.exact_duplicate_count >= 1
    assert report.has_labels is True

    cleaned = preprocess_reviews_df(df_with_dup, drop_exact_duplicates=True)
    assert len(cleaned) <= len(df)

    train_df, val_df, test_df = reviewer_aware_split(cleaned)
    train_revs = set(train_df["reviewer_id"])
    val_revs = set(val_df["reviewer_id"])
    test_revs = set(test_df["reviewer_id"])
    assert train_revs.isdisjoint(val_revs)
    assert train_revs.isdisjoint(test_revs)
    assert val_revs.isdisjoint(test_revs)

    t_tr, t_val, t_te = time_aware_split(cleaned)
    assert t_tr["review_timestamp"].max() <= t_val["review_timestamp"].min()
    assert t_val["review_timestamp"].max() <= t_te["review_timestamp"].min()


def test_text_classifier_and_behavior_model_training(tmp_path: Path):
    df = build_benchmark_training_dataframe()
    text_clf = BaselineTextClassifier()
    t_metrics = text_clf.train_and_evaluate(df, tmp_path / "text.joblib", version_tag="test-v1")
    assert t_metrics["f1_score"] > 0.70
    assert t_metrics["confusion_matrix"]["tp"] > 0

    pred_sus = text_clf.predict("BEST PRODUCT EVER!! Must buy right now!! Five stars 100% recommend!!")
    pred_gen = text_clf.predict("Arrived in 3 days. Hinge is slightly loose but battery holds 8 hours.")
    assert pred_sus.suspicious_probability > pred_gen.suspicious_probability

    beh_clf = BehaviorRiskModel()
    b_metrics = beh_clf.train_and_evaluate(df, tmp_path / "beh.joblib", version_tag="test-beh-v1")
    assert b_metrics["f1_score"] >= 0.50


def test_duplicate_and_semantic_similarity_detection():
    engine = SemanticSimilarityEngine()
    texts = [
        "BEST PRODUCT EVER!! Must buy right now!! Five stars 100% recommend!",
        "best product ever must buy right now five stars 100 recommend",  # exact canonical match
        "BEST PRODUCT EVER!! Must purchase immediately!! 5 stars 100% recommend!",  # near duplicate
        "Used this desk lamp for reading architectural blueprints over two months.",
    ]
    assert compute_content_hash(texts[0]) == compute_content_hash(texts[1])
    pairs = engine.find_similar_pairs(texts, threshold=0.72)
    assert any(p.is_exact_duplicate for p in pairs)
    assert any(p.index_a == 0 and p.index_b == 2 for p in pairs)
    assert all(p.index_b != 3 for p in pairs)


def test_rating_sentiment_mismatch_never_forces_fraud():
    sent = analyze_rating_sentiment(
        "The touch slider was frustrating and annoying at first, terrible confusion, works okay now.",
        rating=5,
        title="Took patience",
    )
    assert sent.is_major_inconsistency is True
    assert sent.mismatch_score >= 0.45

    assessment = compute_explainable_risk(
        text_score=0.18,
        text_calibrated=True,
        similarity_score=0.10,
        behavior_score=0.12,
        rating_sentiment_mismatch=sent.mismatch_score,
        temporal_burst_score=0.0,
        network_cluster_score=0.0,
    )
    assert assessment.verdict != "suspicious"


def test_network_mafia_cluster_and_burst_detection():
    base = datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)
    rows = []
    # Coordinated 3-reviewer ring across 2 products in 1 hour
    for idx, rev in enumerate(["R1", "R2", "R3"]):
        for p_idx, prod in enumerate(["P1", "P2"]):
            rows.append(
                {
                    "review_id": f"RV_{rev}_{prod}",
                    "product_id": prod,
                    "product_name": f"Product {prod}",
                    "reviewer_id": rev,
                    "reviewer_name": rev,
                    "rating": 5,
                    "title": "Amazing",
                    "content": "Incredible product buy today five stars",
                    "review_timestamp": base + timedelta(minutes=idx * 5 + p_idx * 10),
                    "composite_risk_score": 80.0,
                }
            )
    # Normal spaced background reviews on P1 across 5 separate days
    for d in range(1, 6):
        rows.append(
            {
                "review_id": f"NORM_{d}",
                "product_id": "P1",
                "product_name": "Product P1",
                "reviewer_id": f"GEN_{d}",
                "reviewer_name": f"Genuine {d}",
                "rating": 4,
                "title": "Good",
                "content": f"Detailed genuine review number {d} after one week.",
                "review_timestamp": base - timedelta(days=d * 3),
                "composite_risk_score": 15.0,
            }
        )

    df = pd.DataFrame(rows)
    sim_pairs = [
        SimilarityPair(index_a=0, index_b=2, cosine_similarity=0.94, is_exact_duplicate=False, match_type="near_duplicate"),
        SimilarityPair(index_a=2, index_b=4, cosine_similarity=0.92, is_exact_duplicate=False, match_type="near_duplicate"),
    ]
    graph_payload, clusters = build_review_mafia_graph(df, sim_pairs)
    assert graph_payload["stats"]["node_count"] > 0
    assert len(clusters) >= 1
    assert set(["R1", "R2", "R3"]).issubset(set(clusters[0].reviewer_ids))

    # Add extra reviews on base day for P1 to ensure burst threshold triggers
    extra = pd.DataFrame(
        [
            {
                "review_id": f"BURST_{k}",
                "product_id": "P1",
                "rating": 5,
                "review_timestamp": base + timedelta(minutes=30 + k),
            }
            for k in range(5)
        ]
    )
    burst_res = analyze_product_bursts(pd.concat([df, extra], ignore_index=True), "P1")
    assert burst_res.burst_status in {"elevated", "burst_detected"}
    assert len(burst_res.detected_windows) >= 1

    trust = compute_product_trust_score([85.0, 82.0, 20.0], max_burst_score=burst_res.max_burst_score, cluster_count=1)
    assert 0.0 <= trust <= 100.0

    feats = extract_reviewer_features(df)
    assert len(feats) == 8

    summary, checks = _deterministic_investigation_brief(
        {
            "subject_name": "Product P1",
            "burst_status": burst_res.burst_status,
            "summary_stats": {"total_reviews": 8, "suspicious_count": 3, "inconclusive_count": 0, "avg_risk_score": 55.0},
            "clusters": [{"cluster_code": "CLU-001"}],
            "top_findings": ["Detected near-duplicate phrases."],
        }
    )
    assert "Product P1" in summary
    assert len(checks) >= 3
