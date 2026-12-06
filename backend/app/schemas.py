"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["analyst", "investigator"] = "analyst"

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must include both letters and numbers.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


class ReviewSubmissionRequest(BaseModel):
    product_external_id: str = Field(min_length=1, max_length=120)
    product_name: str = Field(default="Submitted Product", min_length=1, max_length=255)
    product_category: str = Field(default="General", min_length=1, max_length=120)
    reviewer_external_id: str = Field(min_length=1, max_length=120)
    reviewer_name: str = Field(default="Anonymous Reviewer", min_length=1, max_length=150)
    account_age_days: int = Field(default=30, ge=0, le=10000)
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=300)
    content: str = Field(min_length=5, max_length=5000)
    review_timestamp: datetime | None = None
    is_synthetic_demo: bool = False


class QuickAnalyzeRequest(BaseModel):
    content: str = Field(min_length=5, max_length=5000)
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=300)
    reviewer_frequency_per_day: float = Field(default=0.2, ge=0.0, le=500.0)
    account_age_days: int = Field(default=180, ge=0, le=10000)


class SignalContribution(BaseModel):
    signal: str
    raw_score: float
    weight: float
    weighted_contribution: float
    calibrated: bool = False
    explanation: str


class ReviewAnalysisResponse(BaseModel):
    review_id: uuid.UUID | None = None
    verdict: Literal["suspicious", "likely_genuine", "inconclusive"]
    composite_risk_score: float
    score_type: str = "heuristic_multi_signal_index"
    text_model_score: float
    text_score_calibrated: bool
    similarity_score: float
    behavior_score: float
    sentiment_polarity: float
    rating_sentiment_mismatch: float
    temporal_burst_score: float
    network_cluster_score: float
    signal_contributions: list[SignalContribution]
    evidence_summary: list[str]
    matched_similar_reviews: list[dict[str, Any]] = []


class ReviewRecordResponse(BaseModel):
    id: uuid.UUID
    external_id: str | None
    product_id: uuid.UUID
    product_name: str
    reviewer_id: uuid.UUID
    reviewer_name: str
    rating: int
    title: str
    content: str
    review_timestamp: datetime
    source_dataset: str
    is_synthetic_demo: bool
    verdict: str | None = None
    composite_risk_score: float | None = None
    similarity_score: float | None = None
    behavior_score: float | None = None
    rating_sentiment_mismatch: float | None = None
    evidence_summary: list[str] = []


class InvestigationCaseCreate(BaseModel):
    title: str = Field(min_length=4, max_length=255)
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    product_id: uuid.UUID | None = None
    cluster_id: uuid.UUID | None = None


class InvestigationCaseUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved", "dismissed"]
    resolution_notes: str = Field(default="", max_length=3000)


class UserRoleUpdate(BaseModel):
    role: Literal["admin", "investigator", "analyst"]
    is_active: bool = True
