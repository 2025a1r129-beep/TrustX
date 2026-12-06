"""Review Burst Intelligence: statistically documented temporal anomaly & distribution shift detection."""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

# Documented detection thresholds (validated in tests/test_burst_intelligence.py)
BURST_VOLUME_Z_THRESHOLD = 2.0
BURST_MIN_WINDOW_REVIEWS = 4
RATING_SHIFT_DELTA_THRESHOLD = 0.30
CONCENTRATION_RATIO_THRESHOLD = 0.45


@dataclass
class BurstDetectionResult:
    product_id: str
    burst_status: str  # normal | elevated | burst_detected
    max_burst_score: float  # [0.0, 1.0]
    timeline: list[dict[str, Any]]
    detected_windows: list[dict[str, Any]]
    review_burst_scores: dict[str, float]


def analyze_product_bursts(reviews_df: pd.DataFrame, product_id: str) -> BurstDetectionResult:
    """Analyze time-based review activity for a product using daily sliding-window statistics."""
    sub = reviews_df[reviews_df["product_id"].astype(str) == str(product_id)].copy()
    if sub.empty:
        return BurstDetectionResult(
            product_id=str(product_id),
            burst_status="normal",
            max_burst_score=0.0,
            timeline=[],
            detected_windows=[],
            review_burst_scores={},
        )

    sub["review_timestamp"] = pd.to_datetime(sub["review_timestamp"], utc=True)
    sub["day"] = sub["review_timestamp"].dt.strftime("%Y-%m-%d")

    total_reviews = len(sub)
    overall_extreme_ratio = float(sub["rating"].isin([1, 5]).mean())
    overall_avg_rating = float(sub["rating"].mean())

    daily = (
        sub.groupby("day", sort=True)
        .agg(
            review_count=("review_id", "count"),
            avg_rating=("rating", "mean"),
            five_star_ratio=("rating", lambda s: float((s == 5).mean())),
            extreme_ratio=("rating", lambda s: float(s.isin([1, 5]).mean())),
        )
        .reset_index()
    )

    counts = daily["review_count"].to_numpy(dtype=float)
    mean_c = float(np.mean(counts))
    std_c = float(np.std(counts)) if len(counts) > 1 else 0.0

    timeline: list[dict[str, Any]] = []
    detected_windows: list[dict[str, Any]] = []
    day_scores: dict[str, float] = {}

    for _, row in daily.iterrows():
        c = float(row["review_count"])
        if std_c > 0.25:
            z_score = (c - mean_c) / std_c
        else:
            z_score = (c - mean_c) / max(1.0, mean_c * 0.5)

        concentration = c / max(1, total_reviews)
        rating_shift = abs(float(row["extreme_ratio"]) - overall_extreme_ratio)
        avg_shift = abs(float(row["avg_rating"]) - overall_avg_rating)

        is_volume_spike = bool(c >= BURST_MIN_WINDOW_REVIEWS and (z_score >= BURST_VOLUME_Z_THRESHOLD or concentration >= CONCENTRATION_RATIO_THRESHOLD))
        is_rating_shift = bool(c >= BURST_MIN_WINDOW_REVIEWS and (rating_shift >= RATING_SHIFT_DELTA_THRESHOLD or avg_shift >= 1.1))

        score = 0.0
        if c >= 2:
            score += min(0.55, max(0.0, z_score / 4.5))
            if c >= BURST_MIN_WINDOW_REVIEWS and concentration >= CONCENTRATION_RATIO_THRESHOLD:
                score += 0.25
            if is_rating_shift:
                score += 0.20
        score = round(min(1.0, score), 4)
        day_str = str(row["day"])
        day_scores[day_str] = score

        anomaly_flag = is_volume_spike or (score >= 0.60)
        timeline_point = {
            "date": day_str,
            "review_count": int(c),
            "avg_rating": round(float(row["avg_rating"]), 2),
            "five_star_ratio": round(float(row["five_star_ratio"]), 3),
            "z_score": round(float(z_score), 2),
            "burst_score": score,
            "is_anomaly": anomaly_flag,
        }
        timeline.append(timeline_point)

        if anomaly_flag:
            reasons = []
            if z_score >= BURST_VOLUME_Z_THRESHOLD:
                reasons.append(f"Volume z-score {z_score:.2f} >= {BURST_VOLUME_Z_THRESHOLD}")
            if concentration >= CONCENTRATION_RATIO_THRESHOLD:
                reasons.append(f"Window concentration {concentration:.0%} >= {CONCENTRATION_RATIO_THRESHOLD:.0%}")
            if is_rating_shift:
                reasons.append("Unusual rating distribution shift in window")
            detected_windows.append({**timeline_point, "reasons": reasons})

    max_score = max((p["burst_score"] for p in timeline), default=0.0)
    if detected_windows and max_score >= 0.60:
        status = "burst_detected"
    elif max_score >= 0.35:
        status = "elevated"
    else:
        status = "normal"

    review_scores = {
        str(row["review_id"]): day_scores.get(str(row["day"]), 0.0)
        for _, row in sub.iterrows()
    }

    return BurstDetectionResult(
        product_id=str(product_id),
        burst_status=status,
        max_burst_score=round(float(max_score), 4),
        timeline=timeline,
        detected_windows=detected_windows,
        review_burst_scores=review_scores,
    )
