"""Rating-sentiment consistency analysis using VADER polarity."""

from dataclasses import dataclass
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_analyzer = SentimentIntensityAnalyzer()


@dataclass
class SentimentConsistencyResult:
    sentiment_polarity: float  # [-1.0, +1.0]
    expected_polarity_from_rating: float  # [-1.0, +1.0]
    mismatch_score: float  # [0.0, 1.0]
    is_major_inconsistency: bool
    explanation: str


def analyze_rating_sentiment(text: str, rating: int, title: str = "") -> SentimentConsistencyResult:
    """Compare review text sentiment polarity against the numerical 1-5 star rating.

    Inconsistency is reported as a supporting anomaly indicator and NEVER alone
    determines fraud (genuine reviews can be sarcastic or contain typos).
    """
    combined = f"{title}. {text}".strip() if title else text.strip()
    scores = _analyzer.polarity_scores(combined)
    compound = float(scores["compound"])  # [-1.0, +1.0]

    # Map star rating 1..5 linearly to [-1.0, +1.0]
    expected = ((float(rating) - 1.0) / 4.0) * 2.0 - 1.0

    # Compute asymmetric discrepancy only when direction conflicts meaningfully
    raw_gap = abs(expected - compound)
    directional_conflict = (rating >= 4 and compound <= -0.25) or (rating <= 2 and compound >= 0.30)

    if directional_conflict:
        mismatch = min(1.0, raw_gap / 1.5)
    elif rating == 3:
        mismatch = min(0.45, raw_gap / 2.2)
    else:
        mismatch = min(0.6, max(0.0, (raw_gap - 0.55) / 1.4))

    is_major = bool(directional_conflict and mismatch >= 0.45)

    if is_major:
        explanation = (
            f"Notable discrepancy: {rating}-star rating (expected polarity {expected:+.2f}) "
            f"conflicts with text sentiment ({compound:+.2f}); flagged for context check, not standalone fraud."
        )
    elif mismatch >= 0.25:
        explanation = (
            f"Mild rating-text variance ({rating} stars vs sentiment {compound:+.2f})."
        )
    else:
        explanation = (
            f"Text sentiment ({compound:+.2f}) aligns with {rating}-star rating."
        )

    return SentimentConsistencyResult(
        sentiment_polarity=round(compound, 4),
        expected_polarity_from_rating=round(expected, 4),
        mismatch_score=round(float(mismatch), 4),
        is_major_inconsistency=is_major,
        explanation=explanation,
    )
