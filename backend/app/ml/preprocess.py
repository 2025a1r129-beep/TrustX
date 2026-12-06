"""Reproducible dataset inspection, preprocessing, deduplication, and leakage-free splitting."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

WHITESPACE_RE = re.compile(r"\s+")
PUNCT_STRIP_RE = re.compile(r"[^\w\s]")


def normalize_text(text: str) -> str:
    """Normalize text deterministically for exact-duplicate hashing and NLP."""
    if not isinstance(text, str):
        return ""
    lowered = text.lower().strip()
    return WHITESPACE_RE.sub(" ", lowered)


def compute_content_hash(text: str) -> str:
    """Compute SHA-256 hash of normalized review text (punctuation-insensitive)."""
    canonical = PUNCT_STRIP_RE.sub("", normalize_text(text))
    canonical = WHITESPACE_RE.sub(" ", canonical).strip()
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class DatasetInspectionReport:
    row_count: int
    columns: list[str]
    missing_counts: dict[str, int]
    exact_duplicate_count: int
    unique_reviewers: int
    unique_products: int
    has_labels: bool
    label_distribution: dict[str, int]
    label_caveat: str


def inspect_dataframe(df: pd.DataFrame) -> DatasetInspectionReport:
    """Inspect structure, missingness, duplicates, and label availability before training."""
    missing_counts = {col: int(df[col].isna().sum()) for col in df.columns}
    has_labels = "label" in df.columns and df["label"].notna().any()
    label_dist: dict[str, int] = {}
    if has_labels:
        vc = df["label"].dropna().astype(str).value_counts()
        label_dist = {str(k): int(v) for k, v in vc.items()}

    hashes = df["content"].fillna("").astype(str).map(compute_content_hash) if "content" in df.columns else pd.Series([], dtype=str)
    exact_dupes = int(hashes.duplicated().sum()) if len(hashes) else 0

    return DatasetInspectionReport(
        row_count=int(len(df)),
        columns=list(df.columns),
        missing_counts=missing_counts,
        exact_duplicate_count=exact_dupes,
        unique_reviewers=int(df["reviewer_id"].nunique()) if "reviewer_id" in df.columns else 0,
        unique_products=int(df["product_id"].nunique()) if "product_id" in df.columns else 0,
        has_labels=bool(has_labels),
        label_distribution=label_dist,
        label_caveat=(
            "Labels from public spam datasets (e.g., YelpChi filter flags) are platform-generated noisy proxies, "
            "not verified ground-truth legal/fraud determinations."
            if has_labels
            else "Dataset is unlabelled; use strictly for unsupervised similarity, burst, and behavioral analysis."
        ),
    )


def preprocess_reviews_df(df: pd.DataFrame, drop_exact_duplicates: bool = True) -> pd.DataFrame:
    """Clean missing values, enforce types, compute content hashes, and optionally remove exact duplicates."""
    required = {"content", "rating"}
    missing_req = required - set(df.columns)
    if missing_req:
        raise ValueError(f"Dataset missing required columns: {sorted(missing_req)}")

    cleaned = df.copy()
    cleaned["content"] = cleaned["content"].fillna("").astype(str).str.strip()
    cleaned = cleaned[cleaned["content"].str.len() >= 3].copy()

    cleaned["rating"] = pd.to_numeric(cleaned["rating"], errors="coerce")
    cleaned = cleaned[cleaned["rating"].between(1, 5)].copy()
    cleaned["rating"] = cleaned["rating"].astype(int)

    if "title" not in cleaned.columns:
        cleaned["title"] = ""
    cleaned["title"] = cleaned["title"].fillna("").astype(str).str.strip()

    if "reviewer_id" not in cleaned.columns:
        cleaned["reviewer_id"] = [f"anon_{i}" for i in range(len(cleaned))]
    cleaned["reviewer_id"] = cleaned["reviewer_id"].fillna("unknown_reviewer").astype(str)

    if "product_id" not in cleaned.columns:
        cleaned["product_id"] = "unknown_product"
    cleaned["product_id"] = cleaned["product_id"].fillna("unknown_product").astype(str)

    if "review_timestamp" not in cleaned.columns:
        cleaned["review_timestamp"] = pd.Timestamp.now(tz="UTC")
    cleaned["review_timestamp"] = pd.to_datetime(cleaned["review_timestamp"], errors="coerce", utc=True)
    cleaned["review_timestamp"] = cleaned["review_timestamp"].fillna(pd.Timestamp.now(tz="UTC"))

    cleaned["normalized_content"] = cleaned["content"].map(normalize_text)
    cleaned["content_hash"] = cleaned["content"].map(compute_content_hash)

    if drop_exact_duplicates:
        # Keep first occurrence per (product_id, reviewer_id, content_hash) to avoid exact-copy leakage
        # while preserving cross-reviewer duplicates if they exist across distinct reviewers.
        cleaned = cleaned.drop_duplicates(subset=["reviewer_id", "product_id", "content_hash"], keep="first").copy()

    cleaned = cleaned.reset_index(drop=True)
    return cleaned


def reviewer_aware_split(
    df: pd.DataFrame,
    val_size: float = 0.15,
    test_size: float = 0.15,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split dataset into train/val/test grouped by reviewer_id so no reviewer spans splits."""
    if len(df) < 10:
        raise ValueError("At least 10 rows are required for train/val/test splitting.")
    if df["reviewer_id"].nunique() < 5:
        raise ValueError("At least 5 unique reviewers are required for reviewer-aware splitting.")

    gss_test = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_val_idx, test_idx = next(gss_test.split(df, groups=df["reviewer_id"]))
    train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    adjusted_val = val_size / max(1e-6, (1.0 - test_size))
    gss_val = GroupShuffleSplit(n_splits=1, test_size=adjusted_val, random_state=random_state + 1)
    train_idx, val_idx = next(gss_val.split(train_val_df, groups=train_val_df["reviewer_id"]))
    train_df = train_val_df.iloc[train_idx].reset_index(drop=True)
    val_df = train_val_df.iloc[val_idx].reset_index(drop=True)
    return train_df, val_df, test_df


def time_aware_split(
    df: pd.DataFrame,
    val_size: float = 0.15,
    test_size: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split dataset chronologically by review_timestamp to prevent future leakage."""
    ordered = df.sort_values("review_timestamp").reset_index(drop=True)
    n = len(ordered)
    train_end = int(np.floor(n * (1.0 - val_size - test_size)))
    val_end = int(np.floor(n * (1.0 - test_size)))
    return (
        ordered.iloc[:train_end].reset_index(drop=True),
        ordered.iloc[train_end:val_end].reset_index(drop=True),
        ordered.iloc[val_end:].reset_index(drop=True),
    )


def load_amazon_reviews_jsonl(path: Path, limit: int = 5000) -> pd.DataFrame:
    """Load Amazon Reviews 2023 JSONL (unlabelled for fraud; used strictly for unsupervised analysis)."""
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= limit:
                break
            item = json.loads(line)
            rows.append(
                {
                    "product_id": str(item.get("parent_asin") or item.get("asin") or "unknown"),
                    "reviewer_id": str(item.get("user_id") or f"amz_user_{i}"),
                    "rating": item.get("rating", 3),
                    "title": str(item.get("title") or ""),
                    "content": str(item.get("text") or ""),
                    "review_timestamp": pd.to_datetime(item.get("timestamp"), unit="ms", utc=True, errors="coerce"),
                    "source_dataset": "amazon_reviews_2023_unlabelled",
                }
            )
    return pd.DataFrame(rows)


def load_yelpchi_csv(path: Path, limit: int = 10000) -> pd.DataFrame:
    """Load YelpChi research CSV if supplied locally (treats filter flag as noisy proxy label)."""
    df = pd.read_csv(path, nrows=limit)
    rename_map = {
        "reviewContent": "content",
        "text": "content",
        "review_text": "content",
        "reviewerID": "reviewer_id",
        "user_id": "reviewer_id",
        "productID": "product_id",
        "item_id": "product_id",
        "date": "review_timestamp",
        "flagged": "label",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
    if "label" in df.columns:
        df["label"] = df["label"].map(lambda x: 1 if str(x).strip().lower() in {"1", "y", "yes", "fake", "spam", "true"} else 0)
    df["source_dataset"] = "yelpchi_proxy_labelled"
    return df
