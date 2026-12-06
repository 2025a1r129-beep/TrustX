"""Reviewer & product behavioral feature engineering and XGBoost risk modeling."""

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from xgboost import XGBClassifier

from app.ml.preprocess import compute_content_hash, reviewer_aware_split

BEHAVIOR_FEATURE_COLS = [
    "review_frequency_per_day",
    "rating_entropy",
    "extreme_rating_ratio",
    "avg_review_length",
    "length_variance",
    "duplicate_ratio",
    "min_inter_review_minutes",
    "burst_participation_count",
    "account_age_days",
]


@dataclass
class ReviewerBehaviorProfile:
    reviewer_id: str
    review_frequency_per_day: float
    rating_entropy: float
    extreme_rating_ratio: float
    avg_review_length: float
    length_variance: float
    duplicate_ratio: float
    min_inter_review_minutes: float
    burst_participation_count: int
    account_age_days: int
    xgboost_behavior_score: float
    anomaly_flags: list[str]


def _shannon_entropy(ratings: list[int]) -> float:
    if not ratings:
        return 0.0
    counts: dict[int, int] = {}
    for r in ratings:
        counts[r] = counts.get(r, 0) + 1
    total = len(ratings)
    entropy = 0.0
    for c in counts.values():
        p = c / total
        if p > 0:
            entropy -= p * math.log2(p)
    return round(entropy, 4)


def extract_reviewer_features(
    df: pd.DataFrame,
    account_age_map: dict[str, int] | None = None,
    burst_counts_map: dict[str, int] | None = None,
) -> pd.DataFrame:
    """Compute structured behavioral features per reviewer from review history."""
    if df.empty:
        return pd.DataFrame(columns=["reviewer_id"] + BEHAVIOR_FEATURE_COLS + ["anomaly_flags"])

    work = df.copy()
    work["review_timestamp"] = pd.to_datetime(work["review_timestamp"], utc=True)
    work["content_len"] = work["content"].fillna("").astype(str).str.len()
    work["content_hash"] = work["content"].fillna("").astype(str).map(compute_content_hash)

    # Identify hashes that appear more than once across the dataset or within reviewer
    global_hash_counts = work["content_hash"].value_counts().to_dict()

    rows: list[dict[str, Any]] = []
    for reviewer_id, grp in work.groupby("reviewer_id"):
        grp_sorted = grp.sort_values("review_timestamp")
        n = len(grp_sorted)
        timestamps = grp_sorted["review_timestamp"].tolist()
        if n > 1:
            span_days = max(1.0 / 24.0, (timestamps[-1] - timestamps[0]).total_seconds() / 86400.0)
            diffs_min = [
                max(0.0, (timestamps[i] - timestamps[i - 1]).total_seconds() / 60.0)
                for i in range(1, n)
            ]
            min_inter_min = float(min(diffs_min))
        else:
            span_days = 1.0
            min_inter_min = 1440.0

        age_days = (account_age_map or {}).get(str(reviewer_id), 90)
        effective_span = max(span_days, min(float(max(age_days, 1)), 30.0)) if n == 1 else span_days
        freq_per_day = float(n / max(effective_span, 1.0 / 24.0))

        ratings = grp_sorted["rating"].astype(int).tolist()
        entropy = _shannon_entropy(ratings)
        extreme_ratio = float(sum(1 for r in ratings if r in (1, 5)) / n)
        lengths = grp_sorted["content_len"].astype(float).tolist()
        avg_len = float(np.mean(lengths))
        len_var = float(np.var(lengths)) if n > 1 else 0.0

        dup_count = sum(1 for h in grp_sorted["content_hash"] if global_hash_counts.get(h, 0) > 1)
        dup_ratio = float(dup_count / n)
        burst_count = int((burst_counts_map or {}).get(str(reviewer_id), 0))

        flags: list[str] = []
        if freq_per_day >= 3.0 and n >= 3:
            flags.append("high_velocity_posting")
        if min_inter_min <= 10.0 and n >= 2:
            flags.append("rapid_sequential_reviews")
        if extreme_ratio >= 0.90 and n >= 3:
            flags.append("extreme_rating_concentration")
        if dup_ratio >= 0.35 and n >= 2:
            flags.append("repeated_or_templated_content")
        if age_days <= 14 and n >= 3:
            flags.append("new_account_high_activity")
        if burst_count >= 2:
            flags.append("recurring_burst_participation")

        rows.append(
            {
                "reviewer_id": str(reviewer_id),
                "review_frequency_per_day": round(freq_per_day, 4),
                "rating_entropy": round(entropy, 4),
                "extreme_rating_ratio": round(extreme_ratio, 4),
                "avg_review_length": round(avg_len, 2),
                "length_variance": round(len_var, 2),
                "duplicate_ratio": round(dup_ratio, 4),
                "min_inter_review_minutes": round(min_inter_min, 2),
                "burst_participation_count": burst_count,
                "account_age_days": int(age_days),
                "anomaly_flags": flags,
            }
        )

    return pd.DataFrame(rows)


class BehaviorRiskModel:
    """XGBoost classifier over structured reviewer behavioral metrics."""

    def __init__(self) -> None:
        self.model: XGBClassifier | None = None
        self.metrics: dict[str, Any] = {}
        self.version_tag: str = "untrained"

    def train_and_evaluate(
        self,
        reviews_df: pd.DataFrame,
        artifact_path: Path,
        account_age_map: dict[str, int] | None = None,
        version_tag: str = "xgb-behavior-v1",
    ) -> dict[str, Any]:
        if "label" not in reviews_df.columns or reviews_df["label"].isna().all():
            raise ValueError("BehaviorRiskModel training requires labelled reviews.")

        train_df, val_df, test_df = reviewer_aware_split(reviews_df, val_size=0.15, test_size=0.15, random_state=42)

        def _build_xy(subset: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
            feats = extract_reviewer_features(subset, account_age_map=account_age_map)
            label_by_rev = subset.groupby("reviewer_id")["label"].mean().round().astype(int).to_dict()
            feats["label"] = feats["reviewer_id"].map(label_by_rev).fillna(0).astype(int)
            return feats[BEHAVIOR_FEATURE_COLS].to_numpy(dtype=np.float32), feats["label"].to_numpy()

        X_train, y_train = _build_xy(train_df)
        X_val, y_val = _build_xy(val_df)
        X_test, y_test = _build_xy(test_df)

        pos = int((y_train == 1).sum())
        neg = int((y_train == 0).sum())
        scale_pos = float(neg / max(1, pos)) if pos > 0 else 1.0

        self.model = XGBClassifier(
            n_estimators=120,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=scale_pos,
            eval_metric="logloss",
            random_state=42,
            n_jobs=2,
        )
        self.model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=False)

        test_probs = self.model.predict_proba(X_test)[:, 1]
        test_preds = (test_probs >= 0.5).astype(int)
        cm = confusion_matrix(y_test, test_preds, labels=[0, 1])
        roc_auc = float(roc_auc_score(y_test, test_probs)) if len(np.unique(y_test)) == 2 else None

        self.version_tag = version_tag
        self.metrics = {
            "split_strategy": "reviewer_aware_group_shuffle_70_15_15",
            "train_reviewers": int(len(y_train)),
            "val_reviewers": int(len(y_val)),
            "test_reviewers": int(len(y_test)),
            "precision": round(float(precision_score(y_test, test_preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, test_preds, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_test, test_preds, zero_division=0)), 4),
            "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
            "confusion_matrix": {
                "tn": int(cm[0, 0]),
                "fp": int(cm[0, 1]),
                "fn": int(cm[1, 0]),
                "tp": int(cm[1, 1]),
            },
            "feature_importances": {
                col: round(float(imp), 4)
                for col, imp in zip(BEHAVIOR_FEATURE_COLS, self.model.feature_importances_)
            },
        }

        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {"model": self.model, "metrics": self.metrics, "version_tag": self.version_tag},
            artifact_path,
        )
        return self.metrics

    def load(self, artifact_path: Path) -> bool:
        if not artifact_path.exists():
            return False
        payload = joblib.load(artifact_path)
        self.model = payload["model"]
        self.metrics = payload.get("metrics", {})
        self.version_tag = str(payload.get("version_tag", "loaded"))
        return True

    def score_features(self, features_df: pd.DataFrame) -> np.ndarray:
        """Return behavior risk probability [0, 1] for each reviewer row."""
        if features_df.empty:
            return np.zeros((0,), dtype=np.float32)

        X = features_df[BEHAVIOR_FEATURE_COLS].to_numpy(dtype=np.float32)
        if self.model is not None:
            return np.asarray(self.model.predict_proba(X)[:, 1], dtype=np.float32)

        # Deterministic heuristic fallback if XGBoost model hasn't been trained yet
        scores = []
        for _, row in features_df.iterrows():
            s = 0.0
            s += min(0.35, float(row["review_frequency_per_day"]) / 10.0)
            s += min(0.25, float(row["duplicate_ratio"]) * 0.5)
            s += 0.15 if float(row["extreme_rating_ratio"]) >= 0.9 else 0.0
            s += 0.15 if float(row["min_inter_review_minutes"]) <= 15.0 else 0.0
            s += 0.10 if int(row["account_age_days"]) <= 14 else 0.0
            scores.append(min(1.0, s))
        return np.asarray(scores, dtype=np.float32)
