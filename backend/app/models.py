"""SQLAlchemy ORM models for all 11 core TRUSTX AI PostgreSQL tables."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="analyst")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'investigator', 'analyst')", name="ck_users_role"),
    )


class Product(Base):
    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False, default="General")
    brand: Mapped[str] = mapped_column(String(120), nullable=False, default="Unknown")
    average_rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    trust_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    burst_status: Mapped[str] = mapped_column(String(32), nullable=False, default="normal")
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    reviews: Mapped[list["Review"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class Reviewer(Base):
    __tablename__ = "reviewers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    account_age_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_reviews: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    average_rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_indicator: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    reviews: Mapped[list["Review"]] = relationship(back_populates="reviewer", cascade="all, delete-orphan")
    behaviour_metrics: Mapped["BehaviourMetric | None"] = relationship(
        back_populates="reviewer", uselist=False, cascade="all, delete-orphan"
    )


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviewers.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    review_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source_dataset: Mapped[str] = mapped_column(String(100), nullable=False, default="user_submission")
    ground_truth_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    product: Mapped["Product"] = relationship(back_populates="reviews")
    reviewer: Mapped["Reviewer"] = relationship(back_populates="reviews")
    analysis: Mapped["ReviewAnalysis | None"] = relationship(
        back_populates="review", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_reviews_rating_range"),
        Index("ix_reviews_product_timestamp", "product_id", "review_timestamp"),
        Index("ix_reviews_reviewer", "reviewer_id"),
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(100), nullable=False)
    dataset_source: Mapped[str] = mapped_column(String(150), nullable=False)
    split_strategy: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_calibrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    hyperparameters: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (UniqueConstraint("model_name", "version_tag", name="uq_model_name_version"),)


class ReviewAnalysis(Base):
    __tablename__ = "review_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviews.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    text_model_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    text_score_calibrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    behavior_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sentiment_polarity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rating_sentiment_mismatch: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    temporal_burst_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    network_cluster_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    composite_risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False, default="inconclusive")
    signal_contributions: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    evidence_summary: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    review: Mapped["Review"] = relationship(back_populates="analysis")

    __table_args__ = (
        CheckConstraint(
            "verdict IN ('suspicious', 'likely_genuine', 'inconclusive')",
            name="ck_review_analysis_verdict",
        ),
        Index("ix_review_analysis_verdict_risk", "verdict", "composite_risk_score"),
    )


class SimilarityResult(Base):
    __tablename__ = "similarity_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False
    )
    review_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False
    )
    cosine_similarity: Mapped[float] = mapped_column(Float, nullable=False)
    is_exact_duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    match_type: Mapped[str] = mapped_column(String(32), nullable=False, default="semantic_template")
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        UniqueConstraint("review_a_id", "review_b_id", name="uq_similarity_pair"),
        Index("ix_similarity_cosine", "cosine_similarity"),
    )


class BehaviourMetric(Base):
    __tablename__ = "behaviour_metrics"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviewers.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    review_frequency_per_day: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rating_entropy: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    extreme_rating_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_review_length: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    length_variance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    duplicate_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    min_inter_review_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    burst_participation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    xgboost_behavior_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    anomaly_flags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    reviewer: Mapped["Reviewer"] = relationship(back_populates="behaviour_metrics")


class FraudCluster(Base):
    __tablename__ = "fraud_clusters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    cluster_type: Mapped[str] = mapped_column(String(64), nullable=False, default="review_mafia_community")
    reviewer_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    product_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    review_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    edge_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    density: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_similarity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cluster_risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class InvestigationCase(Base):
    __tablename__ = "investigation_cases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fraud_clusters.id", ondelete="SET NULL"), nullable=True
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    engine_evidence: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    ai_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recommended_checks: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    resolution_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    user_agent: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
