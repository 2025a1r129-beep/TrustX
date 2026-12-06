"""Explainable Trust Engine: transparent multi-signal risk aggregation and 3-way verdicts."""

from dataclasses import dataclass
from typing import Any

DEFAULT_SIGNAL_WEIGHTS: dict[str, float] = {
    "text": 0.25,
    "similarity": 0.20,
    "behavior": 0.20,
    "rating_sentiment_mismatch": 0.10,
    "temporal_burst": 0.12,
    "network_cluster": 0.13,
}


@dataclass
class ExplainableAssessment:
    composite_risk_score: float  # 0-100 heuristic index
    verdict: str  # suspicious | likely_genuine | inconclusive
    signal_contributions: list[dict[str, Any]]
    evidence_summary: list[str]


def compute_explainable_risk(
    *,
    text_score: float,
    text_calibrated: bool,
    similarity_score: float,
    behavior_score: float,
    rating_sentiment_mismatch: float,
    temporal_burst_score: float,
    network_cluster_score: float,
    weights: dict[str, float] | None = None,
    extra_evidence: list[str] | None = None,
) -> ExplainableAssessment:
    """Combine 6 independent signals into a transparent composite risk index (0-100) and verdict.

    Note: The composite index is an interpretable heuristic aggregation across distinct signal
    families, NOT a calibrated single-model probability.
    """
    w = dict(DEFAULT_SIGNAL_WEIGHTS)
    if weights:
        w.update(weights)
    total_w = sum(w.values()) or 1.0
    w = {k: v / total_w for k, v in w.items()}

    raw = {
        "text": max(0.0, min(1.0, float(text_score))),
        "similarity": max(0.0, min(1.0, float(similarity_score))),
        "behavior": max(0.0, min(1.0, float(behavior_score))),
        "rating_sentiment_mismatch": max(0.0, min(1.0, float(rating_sentiment_mismatch))),
        "temporal_burst": max(0.0, min(1.0, float(temporal_burst_score))),
        "network_cluster": max(0.0, min(1.0, float(network_cluster_score))),
    }

    explanations = {
        "text": (
            f"Linguistic classifier score {raw['text']:.2f}"
            + (" (Platt-calibrated)" if text_calibrated else " (uncalibrated baseline)")
        ),
        "similarity": (
            f"Semantic/duplicate cosine similarity {raw['similarity']:.2f} against corpus"
            if raw["similarity"] >= 0.78
            else f"Low textual overlap ({raw['similarity']:.2f}) with corpus reviews"
        ),
        "behavior": (
            f"Reviewer behavioral risk indicator {raw['behavior']:.2f} from velocity, entropy & history"
        ),
        "rating_sentiment_mismatch": (
            f"Rating-sentiment inconsistency score {raw['rating_sentiment_mismatch']:.2f} (supporting indicator only)"
        ),
        "temporal_burst": (
            f"Product temporal burst score {raw['temporal_burst']:.2f} during review window"
        ),
        "network_cluster": (
            f"Coordinated reviewer network score {raw['network_cluster']:.2f} from graph community structure"
        ),
    }

    contributions: list[dict[str, Any]] = []
    weighted_sum = 0.0
    for key, val in raw.items():
        contrib = val * w[key]
        weighted_sum += contrib
        contributions.append(
            {
                "signal": key,
                "raw_score": round(val, 4),
                "weight": round(w[key], 4),
                "weighted_contribution": round(contrib * 100.0, 2),
                "calibrated": bool(key == "text" and text_calibrated),
                "explanation": explanations[key],
            }
        )

    contributions.sort(key=lambda item: item["weighted_contribution"], reverse=True)
    composite = round(min(100.0, max(0.0, weighted_sum * 100.0)), 2)

    high_signals = [k for k, v in raw.items() if v >= 0.70]
    medium_signals = [k for k, v in raw.items() if 0.40 <= v < 0.70]

    # Guard against single-signal over-classification (especially rating-sentiment mismatch alone)
    if composite >= 62.0 or (len(high_signals) >= 2 and composite >= 48.0):
        verdict = "suspicious"
    elif composite < 35.0 and len(high_signals) == 0:
        verdict = "likely_genuine"
    else:
        verdict = "inconclusive"

    evidence: list[str] = []
    if extra_evidence:
        evidence.extend(extra_evidence)
    for c in contributions[:3]:
        if c["raw_score"] >= 0.45:
            evidence.append(f"{c['signal']}: {c['explanation']}")
    if not evidence:
        evidence.append("All independent risk signals fall within normal baseline ranges.")
    if verdict == "inconclusive" and high_signals:
        evidence.append(
            f"Inconclusive verdict: elevated {', '.join(high_signals)} without broad multi-signal convergence (medium: {len(medium_signals)})."
        )

    return ExplainableAssessment(
        composite_risk_score=composite,
        verdict=verdict,
        signal_contributions=contributions,
        evidence_summary=evidence,
    )


def compute_product_trust_score(
    review_risk_scores: list[float],
    max_burst_score: float,
    cluster_count: int = 0,
) -> float:
    """Compute product-level trust score (0-100, higher = more trustworthy)."""
    if not review_risk_scores:
        return 75.0
    avg_risk = sum(review_risk_scores) / len(review_risk_scores)
    suspicious_ratio = sum(1 for r in review_risk_scores if r >= 62.0) / len(review_risk_scores)
    burst_penalty = max_burst_score * 18.0
    cluster_penalty = min(15.0, cluster_count * 6.0)
    trust = 100.0 - (0.55 * avg_risk + 25.0 * suspicious_ratio + burst_penalty + cluster_penalty)
    return round(min(100.0, max(0.0, trust)), 2)
