"""Review submission, CSV batch upload, listing, and single-review analysis endpoints."""

from datetime import datetime, timezone
import io
from typing import Any
import uuid

import pandas as pd
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status

from app.database import get_db
from app.ml.preprocess import compute_content_hash
from app.models import Product, Review, ReviewAnalysis, Reviewer, User
from app.schemas import (
    QuickAnalyzeRequest,
    ReviewAnalysisResponse,
    ReviewRecordResponse,
    ReviewSubmissionRequest,
)
from app.security import (
    get_current_user,
    limiter,
    record_audit_log,
    sanitize_text_input,
    validate_csv_upload,
)
from app.services.analysis_pipeline import quick_analyze_text, recompute_full_corpus_intelligence

router = APIRouter(tags=["Reviews & Analysis"])


def _upsert_product(
    db: Session,
    external_id: str,
    name: str,
    category: str,
    is_demo: bool,
) -> Product:
    prod = db.scalar(select(Product).where(Product.external_id == external_id))
    if prod is None:
        prod = Product(
            external_id=external_id,
            name=sanitize_text_input(name, 255),
            category=sanitize_text_input(category, 120),
            is_synthetic_demo=is_demo,
        )
        db.add(prod)
        db.flush()
    return prod


def _upsert_reviewer(
    db: Session,
    external_id: str,
    display_name: str,
    account_age_days: int,
    is_demo: bool,
) -> Reviewer:
    rev = db.scalar(select(Reviewer).where(Reviewer.external_id == external_id))
    if rev is None:
        rev = Reviewer(
            external_id=external_id,
            display_name=sanitize_text_input(display_name, 150),
            account_age_days=account_age_days,
            is_synthetic_demo=is_demo,
        )
        db.add(rev)
        db.flush()
    return rev


@router.post("/api/analysis/quick", response_model=ReviewAnalysisResponse)
@limiter.limit("60/minute")
def analyze_review_quick(
    payload: QuickAnalyzeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Run multi-signal analysis on arbitrary review text against the stored corpus."""
    recent_reviews = list(db.scalars(select(Review).order_by(desc(Review.created_at)).limit(250)).all())
    corpus_texts = [r.content for r in recent_reviews]
    corpus_ids = [str(r.id) for r in recent_reviews]

    result = quick_analyze_text(
        content=sanitize_text_input(payload.content, 5000),
        rating=payload.rating,
        title=sanitize_text_input(payload.title, 300),
        reviewer_frequency_per_day=payload.reviewer_frequency_per_day,
        account_age_days=payload.account_age_days,
        corpus_texts=corpus_texts,
        corpus_ids=corpus_ids,
    )
    record_audit_log(
        db,
        action="quick_review_analyzed",
        resource_type="analysis",
        user_id=current_user.id,
        request=request,
        details={"verdict": result["verdict"], "composite_risk_score": result["composite_risk_score"]},
    )
    return result


@router.post("/api/reviews/submit", response_model=ReviewAnalysisResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("40/minute")
def submit_and_analyze_review(
    payload: ReviewSubmissionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Persist a new review in PostgreSQL and execute full multi-signal + graph/burst recomputation."""
    prod = _upsert_product(
        db,
        sanitize_text_input(payload.product_external_id, 120),
        payload.product_name,
        payload.product_category,
        payload.is_synthetic_demo,
    )
    rev = _upsert_reviewer(
        db,
        sanitize_text_input(payload.reviewer_external_id, 120),
        payload.reviewer_name,
        payload.account_age_days,
        payload.is_synthetic_demo,
    )
    clean_content = sanitize_text_input(payload.content, 5000)
    clean_title = sanitize_text_input(payload.title, 300)

    review = Review(
        external_id=f"SUB-{uuid.uuid4().hex[:12]}",
        product_id=prod.id,
        reviewer_id=rev.id,
        rating=payload.rating,
        title=clean_title,
        content=clean_content,
        content_hash=compute_content_hash(clean_content),
        review_timestamp=payload.review_timestamp or datetime.now(timezone.utc),
        source_dataset="user_submission",
        is_synthetic_demo=payload.is_synthetic_demo,
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    recompute_full_corpus_intelligence(db, include_demo=True)

    ra = db.scalar(select(ReviewAnalysis).where(ReviewAnalysis.review_id == review.id))
    if ra is None:
        raise HTTPException(status_code=500, detail="Review analysis record was not produced.")

    record_audit_log(
        db,
        action="review_submitted",
        resource_type="review",
        resource_id=str(review.id),
        user_id=current_user.id,
        request=request,
        status_code=201,
        details={"verdict": ra.verdict, "composite_risk_score": ra.composite_risk_score},
    )

    return {
        "review_id": review.id,
        "verdict": ra.verdict,
        "composite_risk_score": ra.composite_risk_score,
        "score_type": "heuristic_multi_signal_index",
        "text_model_score": ra.text_model_score,
        "text_score_calibrated": ra.text_score_calibrated,
        "similarity_score": ra.similarity_score,
        "behavior_score": ra.behavior_score,
        "sentiment_polarity": ra.sentiment_polarity,
        "rating_sentiment_mismatch": ra.rating_sentiment_mismatch,
        "temporal_burst_score": ra.temporal_burst_score,
        "network_cluster_score": ra.network_cluster_score,
        "signal_contributions": ra.signal_contributions.get("signals", []),
        "evidence_summary": ra.evidence_summary,
        "matched_similar_reviews": [],
    }


@router.post("/api/reviews/upload-csv")
@limiter.limit("10/minute")
async def upload_reviews_csv(
    request: Request,
    file: UploadFile = File(...),
    is_synthetic_demo: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Validate and ingest a CSV batch of reviews, then run full detection intelligence."""
    raw_bytes = await validate_csv_upload(file)
    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to parse CSV: {exc}") from exc

    required = {"product_id", "reviewer_id", "rating", "content"}
    missing = required - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"CSV missing required columns: {sorted(missing)}. Required: product_id, reviewer_id, rating, content.",
        )

    if len(df) > 500:
        raise HTTPException(status_code=400, detail="Batch CSV limit is 500 rows per upload for safety.")

    ingested = 0
    skipped = 0
    for idx, row in df.iterrows():
        content_raw = str(row.get("content") or "").strip()
        try:
            rating_val = int(float(row.get("rating")))
        except (TypeError, ValueError):
            skipped += 1
            continue
        if len(content_raw) < 5 or not (1 <= rating_val <= 5):
            skipped += 1
            continue

        prod_ext = sanitize_text_input(str(row.get("product_id")), 120)
        prod_name = str(row.get("product_name") or prod_ext)
        rev_ext = sanitize_text_input(str(row.get("reviewer_id")), 120)
        rev_name = str(row.get("reviewer_name") or rev_ext)
        title_val = sanitize_text_input(str(row.get("title") or ""), 300)
        content_val = sanitize_text_input(content_raw, 5000)

        ts = pd.to_datetime(row.get("review_timestamp"), utc=True, errors="coerce")
        review_ts = ts.to_pydatetime() if pd.notna(ts) else datetime.now(timezone.utc)

        prod = _upsert_product(db, prod_ext, prod_name, str(row.get("category") or "Uploaded"), is_synthetic_demo)
        rev = _upsert_reviewer(db, rev_ext, rev_name, int(row.get("account_age_days") or 30), is_synthetic_demo)

        db.add(
            Review(
                external_id=f"CSV-{uuid.uuid4().hex[:10]}-{idx}",
                product_id=prod.id,
                reviewer_id=rev.id,
                rating=rating_val,
                title=title_val,
                content=content_val,
                content_hash=compute_content_hash(content_val),
                review_timestamp=review_ts,
                source_dataset="csv_upload",
                is_synthetic_demo=is_synthetic_demo,
            )
        )
        ingested += 1

    db.commit()
    summary = recompute_full_corpus_intelligence(db, include_demo=True)

    record_audit_log(
        db,
        action="csv_reviews_uploaded",
        resource_type="review_batch",
        user_id=current_user.id,
        request=request,
        details={"filename": file.filename, "ingested": ingested, "skipped": skipped},
    )

    return {
        "filename": file.filename,
        "ingested_rows": ingested,
        "skipped_rows": skipped,
        **summary,
    }


@router.get("/api/reviews", response_model=list[ReviewRecordResponse])
def list_reviews(
    verdict: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    product_id: uuid.UUID | None = Query(default=None),
    reviewer_id: uuid.UUID | None = Query(default=None),
    demo_only: bool | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = (
        select(Review, Product.name, Reviewer.display_name, ReviewAnalysis)
        .join(Product, Review.product_id == Product.id)
        .join(Reviewer, Review.reviewer_id == Reviewer.id)
        .outerjoin(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
        .order_by(desc(Review.review_timestamp))
    )
    if product_id is not None:
        stmt = stmt.where(Review.product_id == product_id)
    if reviewer_id is not None:
        stmt = stmt.where(Review.reviewer_id == reviewer_id)
    if demo_only is not None:
        stmt = stmt.where(Review.is_synthetic_demo.is_(demo_only))
    if verdict and verdict != "all":
        stmt = stmt.where(ReviewAnalysis.verdict == verdict)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(Review.content.ilike(pattern) | Product.name.ilike(pattern) | Reviewer.display_name.ilike(pattern))

    rows = db.execute(stmt.limit(limit)).all()
    results: list[dict[str, Any]] = []
    for r, pname, rname, ra in rows:
        results.append(
            {
                "id": r.id,
                "external_id": r.external_id,
                "product_id": r.product_id,
                "product_name": pname,
                "reviewer_id": r.reviewer_id,
                "reviewer_name": rname,
                "rating": r.rating,
                "title": r.title,
                "content": r.content,
                "review_timestamp": r.review_timestamp,
                "source_dataset": r.source_dataset,
                "is_synthetic_demo": r.is_synthetic_demo,
                "verdict": ra.verdict if ra else None,
                "composite_risk_score": ra.composite_risk_score if ra else None,
                "similarity_score": ra.similarity_score if ra else None,
                "behavior_score": ra.behavior_score if ra else None,
                "rating_sentiment_mismatch": ra.rating_sentiment_mismatch if ra else None,
                "evidence_summary": ra.evidence_summary if ra else [],
            }
        )
    return results


@router.get("/api/analysis/{review_id}", response_model=ReviewAnalysisResponse)
def get_review_analysis_detail(
    review_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    ra = db.scalar(select(ReviewAnalysis).where(ReviewAnalysis.review_id == review_id))
    if ra is None:
        raise HTTPException(status_code=404, detail="Analysis not found for this review.")
    return {
        "review_id": review_id,
        "verdict": ra.verdict,
        "composite_risk_score": ra.composite_risk_score,
        "score_type": "heuristic_multi_signal_index",
        "text_model_score": ra.text_model_score,
        "text_score_calibrated": ra.text_score_calibrated,
        "similarity_score": ra.similarity_score,
        "behavior_score": ra.behavior_score,
        "sentiment_polarity": ra.sentiment_polarity,
        "rating_sentiment_mismatch": ra.rating_sentiment_mismatch,
        "temporal_burst_score": ra.temporal_burst_score,
        "network_cluster_score": ra.network_cluster_score,
        "signal_contributions": ra.signal_contributions.get("signals", []),
        "evidence_summary": ra.evidence_summary,
        "matched_similar_reviews": [],
    }


@router.post("/api/analysis/recompute")
def trigger_recompute(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    res = recompute_full_corpus_intelligence(db, include_demo=True)
    record_audit_log(
        db,
        action="corpus_recompute",
        resource_type="analysis",
        user_id=current_user.id,
        request=request,
        details=res,
    )
    return res
