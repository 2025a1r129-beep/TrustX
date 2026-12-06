"""Product, Reviewer, Similarity, NetworkX Mafia Graph, Burst & Model Analytics endpoints."""

from typing import Any
import uuid

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.ml.burst_intelligence import analyze_product_bursts
from app.ml.network_intelligence import build_review_mafia_graph
from app.ml.similarity_engine import SimilarityPair
from app.models import (
    BehaviourMetric,
    FraudCluster,
    InvestigationCase,
    ModelVersion,
    Product,
    Review,
    ReviewAnalysis,
    Reviewer,
    SimilarityResult,
    User,
)
from app.security import get_current_user, record_audit_log, require_roles

router = APIRouter(tags=["Intelligence & Analytics"])


class ClusterStatusUpdate(BaseModel):
    status: str


@router.get("/api/products")
def list_products(
    demo_only: bool | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = select(Product).order_by(Product.trust_score.asc())
    if demo_only is not None:
        stmt = stmt.where(Product.is_synthetic_demo.is_(demo_only))
    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search.strip()}%") | Product.category.ilike(f"%{search.strip()}%"))

    products = list(db.scalars(stmt).all())
    out: list[dict[str, Any]] = []
    for p in products:
        analyses = list(
            db.scalars(
                select(ReviewAnalysis)
                .join(Review, Review.id == ReviewAnalysis.review_id)
                .where(Review.product_id == p.id)
            ).all()
        )
        suspicious_cnt = sum(1 for a in analyses if a.verdict == "suspicious")
        inconclusive_cnt = sum(1 for a in analyses if a.verdict == "inconclusive")
        out.append(
            {
                "id": str(p.id),
                "external_id": p.external_id,
                "name": p.name,
                "category": p.category,
                "brand": p.brand,
                "average_rating": p.average_rating,
                "review_count": p.review_count,
                "trust_score": p.trust_score,
                "burst_status": p.burst_status,
                "suspicious_count": suspicious_cnt,
                "inconclusive_count": inconclusive_cnt,
                "is_synthetic_demo": p.is_synthetic_demo,
            }
        )
    return out


@router.get("/api/products/{product_id}")
def get_product_intelligence(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    prod = db.get(Product, product_id)
    if prod is None:
        raise HTTPException(status_code=404, detail="Product not found.")

    rows = db.execute(
        select(Review, Reviewer.display_name, ReviewAnalysis)
        .join(Reviewer, Review.reviewer_id == Reviewer.id)
        .outerjoin(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
        .where(Review.product_id == product_id)
        .order_by(desc(Review.review_timestamp))
    ).all()

    df_rows = [
        {
            "review_id": str(r.id),
            "product_id": str(r.product_id),
            "rating": r.rating,
            "review_timestamp": r.review_timestamp,
        }
        for r, _, _ in rows
    ]
    burst = analyze_product_bursts(pd.DataFrame(df_rows), str(product_id)) if df_rows else None

    rating_dist = {str(star): 0 for star in range(1, 6)}
    reviews_out = []
    for r, rname, ra in rows:
        rating_dist[str(r.rating)] = rating_dist.get(str(r.rating), 0) + 1
        reviews_out.append(
            {
                "id": str(r.id),
                "reviewer_id": str(r.reviewer_id),
                "reviewer_name": rname,
                "rating": r.rating,
                "title": r.title,
                "content": r.content,
                "review_timestamp": r.review_timestamp,
                "verdict": ra.verdict if ra else "inconclusive",
                "composite_risk_score": ra.composite_risk_score if ra else 0.0,
                "rating_sentiment_mismatch": ra.rating_sentiment_mismatch if ra else 0.0,
                "evidence_summary": ra.evidence_summary if ra else [],
            }
        )

    return {
        "product": {
            "id": str(prod.id),
            "external_id": prod.external_id,
            "name": prod.name,
            "category": prod.category,
            "brand": prod.brand,
            "average_rating": prod.average_rating,
            "review_count": prod.review_count,
            "trust_score": prod.trust_score,
            "burst_status": prod.burst_status,
            "is_synthetic_demo": prod.is_synthetic_demo,
        },
        "rating_distribution": [{"rating": f"{k}★", "count": v} for k, v in rating_dist.items()],
        "burst_timeline": burst.timeline if burst else [],
        "detected_burst_windows": burst.detected_windows if burst else [],
        "reviews": reviews_out,
    }


@router.get("/api/reviewers")
def list_reviewers(
    demo_only: bool | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = (
        select(Reviewer, BehaviourMetric)
        .outerjoin(BehaviourMetric, BehaviourMetric.reviewer_id == Reviewer.id)
        .order_by(desc(Reviewer.risk_indicator))
    )
    if demo_only is not None:
        stmt = stmt.where(Reviewer.is_synthetic_demo.is_(demo_only))
    if search:
        stmt = stmt.where(Reviewer.display_name.ilike(f"%{search.strip()}%"))

    rows = db.execute(stmt).all()
    return [
        {
            "id": str(rev.id),
            "external_id": rev.external_id,
            "display_name": rev.display_name,
            "account_age_days": rev.account_age_days,
            "total_reviews": rev.total_reviews,
            "average_rating": rev.average_rating,
            "risk_indicator": rev.risk_indicator,
            "is_synthetic_demo": rev.is_synthetic_demo,
            "behavior_metrics": {
                "review_frequency_per_day": bm.review_frequency_per_day if bm else 0.0,
                "rating_entropy": bm.rating_entropy if bm else 0.0,
                "extreme_rating_ratio": bm.extreme_rating_ratio if bm else 0.0,
                "duplicate_ratio": bm.duplicate_ratio if bm else 0.0,
                "min_inter_review_minutes": bm.min_inter_review_minutes if bm else 0.0,
                "burst_participation_count": bm.burst_participation_count if bm else 0,
                "xgboost_behavior_score": bm.xgboost_behavior_score if bm else 0.0,
                "anomaly_flags": bm.anomaly_flags if bm else [],
            },
        }
        for rev, bm in rows
    ]


@router.get("/api/reviewers/{reviewer_id}")
def get_reviewer_detail(
    reviewer_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    rev = db.get(Reviewer, reviewer_id)
    if rev is None:
        raise HTTPException(status_code=404, detail="Reviewer not found.")
    bm = db.scalar(select(BehaviourMetric).where(BehaviourMetric.reviewer_id == reviewer_id))
    rows = db.execute(
        select(Review, Product.name, ReviewAnalysis)
        .join(Product, Review.product_id == Product.id)
        .outerjoin(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
        .where(Review.reviewer_id == reviewer_id)
        .order_by(desc(Review.review_timestamp))
    ).all()
    return {
        "reviewer": {
            "id": str(rev.id),
            "external_id": rev.external_id,
            "display_name": rev.display_name,
            "account_age_days": rev.account_age_days,
            "total_reviews": rev.total_reviews,
            "average_rating": rev.average_rating,
            "risk_indicator": rev.risk_indicator,
            "is_synthetic_demo": rev.is_synthetic_demo,
        },
        "behavior_metrics": {
            "review_frequency_per_day": bm.review_frequency_per_day if bm else 0.0,
            "rating_entropy": bm.rating_entropy if bm else 0.0,
            "extreme_rating_ratio": bm.extreme_rating_ratio if bm else 0.0,
            "avg_review_length": bm.avg_review_length if bm else 0.0,
            "length_variance": bm.length_variance if bm else 0.0,
            "duplicate_ratio": bm.duplicate_ratio if bm else 0.0,
            "min_inter_review_minutes": bm.min_inter_review_minutes if bm else 0.0,
            "burst_participation_count": bm.burst_participation_count if bm else 0,
            "xgboost_behavior_score": bm.xgboost_behavior_score if bm else 0.0,
            "anomaly_flags": bm.anomaly_flags if bm else [],
        },
        "reviews": [
            {
                "id": str(r.id),
                "product_name": pname,
                "rating": r.rating,
                "title": r.title,
                "content": r.content,
                "review_timestamp": r.review_timestamp,
                "verdict": ra.verdict if ra else "inconclusive",
                "composite_risk_score": ra.composite_risk_score if ra else 0.0,
            }
            for r, pname, ra in rows
        ],
    }


@router.get("/api/similarity/pairs")
def list_similarity_pairs(
    min_cosine: float = Query(default=0.78, ge=0.0, le=1.0),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    pairs = list(
        db.scalars(
            select(SimilarityResult)
            .where(SimilarityResult.cosine_similarity >= min_cosine)
            .order_by(desc(SimilarityResult.cosine_similarity))
            .limit(limit)
        ).all()
    )
    if not pairs:
        return []

    review_ids = {p.review_a_id for p in pairs} | {p.review_b_id for p in pairs}
    rev_rows = db.execute(
        select(Review, Reviewer.display_name, Product.name)
        .join(Reviewer, Review.reviewer_id == Reviewer.id)
        .join(Product, Review.product_id == Product.id)
        .where(Review.id.in_(review_ids))
    ).all()
    rev_map = {r.id: (r, rname, pname) for r, rname, pname in rev_rows}

    out = []
    for p in pairs:
        a = rev_map.get(p.review_a_id)
        b = rev_map.get(p.review_b_id)
        if not a or not b:
            continue
        out.append(
            {
                "id": str(p.id),
                "cosine_similarity": p.cosine_similarity,
                "is_exact_duplicate": p.is_exact_duplicate,
                "match_type": p.match_type,
                "review_a": {
                    "id": str(a[0].id),
                    "reviewer": a[1],
                    "product": a[2],
                    "rating": a[0].rating,
                    "snippet": a[0].content[:160],
                },
                "review_b": {
                    "id": str(b[0].id),
                    "reviewer": b[1],
                    "product": b[2],
                    "rating": b[0].rating,
                    "snippet": b[0].content[:160],
                },
            }
        )
    return out


@router.get("/api/network/graph")
def get_network_graph(
    demo_only: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    stmt = (
        select(Review, Product.name, Reviewer.display_name, ReviewAnalysis)
        .join(Product, Review.product_id == Product.id)
        .join(Reviewer, Review.reviewer_id == Reviewer.id)
        .outerjoin(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
        .limit(250)
    )
    if demo_only is not None:
        stmt = stmt.where(Review.is_synthetic_demo.is_(demo_only))
    rows = db.execute(stmt).all()
    if not rows:
        return {"nodes": [], "edges": [], "stats": {"node_count": 0, "edge_count": 0, "detected_clusters": 0}}

    df_rows = []
    id_to_idx: dict[str, int] = {}
    for idx, (r, pname, rname, ra) in enumerate(rows):
        id_to_idx[str(r.id)] = idx
        df_rows.append(
            {
                "review_id": str(r.id),
                "product_id": str(r.product_id),
                "product_name": pname,
                "reviewer_id": str(r.reviewer_id),
                "reviewer_name": rname,
                "rating": r.rating,
                "title": r.title,
                "content": r.content,
                "review_timestamp": r.review_timestamp,
                "composite_risk_score": ra.composite_risk_score if ra else 0.0,
            }
        )

    stored_sims = list(db.scalars(select(SimilarityResult)).all())
    sim_pairs: list[SimilarityPair] = []
    for sr in stored_sims:
        ia = id_to_idx.get(str(sr.review_a_id))
        ib = id_to_idx.get(str(sr.review_b_id))
        if ia is not None and ib is not None:
            sim_pairs.append(
                SimilarityPair(
                    index_a=ia,
                    index_b=ib,
                    cosine_similarity=sr.cosine_similarity,
                    is_exact_duplicate=sr.is_exact_duplicate,
                    match_type=sr.match_type,
                )
            )

    graph_payload, _ = build_review_mafia_graph(pd.DataFrame(df_rows), sim_pairs)
    return graph_payload


@router.get("/api/network/clusters")
def list_fraud_clusters(
    demo_only: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = select(FraudCluster).order_by(desc(FraudCluster.cluster_risk_score))
    if demo_only is not None:
        stmt = stmt.where(FraudCluster.is_synthetic_demo.is_(demo_only))
    clusters = list(db.scalars(stmt).all())

    reviewers_map = {str(r.id): r.display_name for r in db.scalars(select(Reviewer)).all()}
    products_map = {str(p.id): p.name for p in db.scalars(select(Product)).all()}

    return [
        {
            "id": str(c.id),
            "cluster_code": c.cluster_code,
            "cluster_type": c.cluster_type,
            "reviewer_ids": c.reviewer_ids,
            "reviewer_names": [reviewers_map.get(rid, rid) for rid in c.reviewer_ids],
            "product_ids": c.product_ids,
            "product_names": [products_map.get(pid, pid) for pid in c.product_ids],
            "review_count": len(c.review_ids),
            "edge_count": c.edge_count,
            "density": c.density,
            "avg_similarity": c.avg_similarity,
            "cluster_risk_score": c.cluster_risk_score,
            "evidence": c.evidence,
            "status": c.status,
            "is_synthetic_demo": c.is_synthetic_demo,
            "detected_at": c.detected_at,
        }
        for c in clusters
    ]


@router.patch("/api/network/clusters/{cluster_id}")
def update_cluster_status(
    cluster_id: uuid.UUID,
    payload: ClusterStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "investigator")),
) -> dict[str, Any]:
    if payload.status not in {"open", "under_review", "resolved", "dismissed"}:
        raise HTTPException(status_code=400, detail="Invalid cluster status.")
    clu = db.get(FraudCluster, cluster_id)
    if clu is None:
        raise HTTPException(status_code=404, detail="Cluster not found.")
    clu.status = payload.status
    db.commit()
    record_audit_log(
        db,
        action="cluster_status_updated",
        resource_type="fraud_cluster",
        resource_id=str(cluster_id),
        user_id=current_user.id,
        request=request,
        details={"status": payload.status},
    )
    return {"id": str(clu.id), "status": clu.status}


@router.get("/api/analytics/overview")
def get_analytics_overview(
    demo_only: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    r_stmt = select(Review, ReviewAnalysis).outerjoin(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
    if demo_only is not None:
        r_stmt = r_stmt.where(Review.is_synthetic_demo.is_(demo_only))
    rows = db.execute(r_stmt).all()

    total_reviews = len(rows)
    verdicts = {"suspicious": 0, "inconclusive": 0, "likely_genuine": 0}
    risk_scores: list[float] = []
    signal_totals = {
        "text": 0.0,
        "similarity": 0.0,
        "behavior": 0.0,
        "mismatch": 0.0,
        "burst": 0.0,
        "network": 0.0,
    }

    for _, ra in rows:
        if ra is None:
            continue
        verdicts[ra.verdict] = verdicts.get(ra.verdict, 0) + 1
        risk_scores.append(ra.composite_risk_score)
        signal_totals["text"] += ra.text_model_score
        signal_totals["similarity"] += ra.similarity_score
        signal_totals["behavior"] += ra.behavior_score
        signal_totals["mismatch"] += ra.rating_sentiment_mismatch
        signal_totals["burst"] += ra.temporal_burst_score
        signal_totals["network"] += ra.network_cluster_score

    analyzed_n = max(1, len(risk_scores))
    prod_q = select(Product)
    clu_q = select(FraudCluster)
    case_q = select(InvestigationCase)
    if demo_only is not None:
        prod_q = prod_q.where(Product.is_synthetic_demo.is_(demo_only))
        clu_q = clu_q.where(FraudCluster.is_synthetic_demo.is_(demo_only))
        case_q = case_q.where(InvestigationCase.is_synthetic_demo.is_(demo_only))

    products = list(db.scalars(prod_q).all())
    clusters = list(db.scalars(clu_q).all())
    cases = list(db.scalars(case_q).all())

    avg_trust = round(sum(p.trust_score for p in products) / max(1, len(products)), 2) if products else 0.0
    burst_alerts = sum(1 for p in products if p.burst_status in {"elevated", "burst_detected"})
    open_cases = sum(1 for c in cases if c.status in {"open", "in_progress"})

    return {
        "kpis": {
            "total_reviews": total_reviews,
            "suspicious_reviews": verdicts["suspicious"],
            "inconclusive_reviews": verdicts["inconclusive"],
            "likely_genuine_reviews": verdicts["likely_genuine"],
            "avg_composite_risk": round(sum(risk_scores) / analyzed_n, 2) if risk_scores else 0.0,
            "avg_product_trust": avg_trust,
            "active_clusters": len(clusters),
            "burst_alerts": burst_alerts,
            "open_cases": open_cases,
        },
        "verdict_distribution": [
            {"name": "Suspicious", "value": verdicts["suspicious"], "color": "#ef4444"},
            {"name": "Inconclusive", "value": verdicts["inconclusive"], "color": "#f59e0b"},
            {"name": "Likely Genuine", "value": verdicts["likely_genuine"], "color": "#10b981"},
        ],
        "signal_averages": [
            {"signal": "Text Model", "average": round((signal_totals["text"] / analyzed_n) * 100, 1)},
            {"signal": "Similarity", "average": round((signal_totals["similarity"] / analyzed_n) * 100, 1)},
            {"signal": "Behavior", "average": round((signal_totals["behavior"] / analyzed_n) * 100, 1)},
            {"signal": "Sentiment Gap", "average": round((signal_totals["mismatch"] / analyzed_n) * 100, 1)},
            {"signal": "Burst Index", "average": round((signal_totals["burst"] / analyzed_n) * 100, 1)},
            {"signal": "Network Graph", "average": round((signal_totals["network"] / analyzed_n) * 100, 1)},
        ],
    }


@router.get("/api/analytics/models")
def get_model_versions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    models = list(db.scalars(select(ModelVersion).order_by(desc(ModelVersion.trained_at))).all())
    return [
        {
            "id": str(m.id),
            "model_name": m.model_name,
            "version_tag": m.version_tag,
            "algorithm": m.algorithm,
            "dataset_source": m.dataset_source,
            "split_strategy": m.split_strategy,
            "is_active": m.is_active,
            "is_calibrated": m.is_calibrated,
            "metrics": m.metrics,
            "hyperparameters": m.hyperparameters,
            "trained_at": m.trained_at,
        }
        for m in models
    ]
