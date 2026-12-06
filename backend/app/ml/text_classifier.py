"""TF-IDF + Calibrated Logistic Regression baseline text classifier with honest evaluation & threshold tuning."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import platform

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from app.ml.preprocess import normalize_text, preprocess_reviews_df, reviewer_aware_split


@dataclass
class TextModelPrediction:
    suspicious_probability: float
    predicted_suspicious: bool
    is_calibrated: bool
    threshold_used: float
    top_contributing_terms: list[dict[str, Any]]


class BaselineTextClassifier:
    """TF-IDF + Calibrated Logistic Regression review text classifier."""

    def __init__(self) -> None:
        self.vectorizer: TfidfVectorizer | None = None
        self.base_clf: LogisticRegression | None = None
        self.calibrated_clf: CalibratedClassifierCV | None = None
        self.threshold: float = 0.5
        self.is_calibrated: bool = False
        self.metrics: dict[str, Any] = {}
        self.version_tag: str = "untrained"

    def train_and_evaluate(
        self,
        df: pd.DataFrame,
        artifact_path: Path,
        version_tag: str = "tfidf-logreg-v1",
        min_df: int = 1,
    ) -> dict[str, Any]:
        """Train on reviewer-aware split, tune threshold on validation F1, evaluate on held-out test."""
        if "label" not in df.columns or df["label"].isna().all():
            raise ValueError("Training requires labelled rows ('label' column with 0/1).")

        cleaned = preprocess_reviews_df(df, drop_exact_duplicates=True)
        cleaned["label"] = cleaned["label"].astype(int)

        train_df, val_df, test_df = reviewer_aware_split(cleaned, val_size=0.15, test_size=0.15, random_state=42)

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=20000,
            sublinear_tf=True,
            min_df=min_df,
            strip_accents="unicode",
        )
        X_train = self.vectorizer.fit_transform(train_df["normalized_content"])
        y_train = train_df["label"].to_numpy()

        X_val = self.vectorizer.transform(val_df["normalized_content"])
        y_val = val_df["label"].to_numpy()

        X_test = self.vectorizer.transform(test_df["normalized_content"])
        y_test = test_df["label"].to_numpy()

        self.base_clf = LogisticRegression(
            C=1.5,
            max_iter=1000,
            class_weight="balanced",
            solver="liblinear",
            random_state=42,
        )
        self.base_clf.fit(X_train, y_train)

        # Platt sigmoid calibration on training folds (cv=3 when class counts allow)
        min_class_count = int(min(np.bincount(y_train))) if len(np.unique(y_train)) > 1 else 0
        if min_class_count >= 3:
            cv_folds = min(5, min_class_count)
            self.calibrated_clf = CalibratedClassifierCV(
                estimator=LogisticRegression(
                    C=1.5,
                    max_iter=1000,
                    class_weight="balanced",
                    solver="liblinear",
                    random_state=42,
                ),
                method="sigmoid",
                cv=cv_folds,
            )
            self.calibrated_clf.fit(X_train, y_train)
            self.is_calibrated = True
        else:
            self.calibrated_clf = None
            self.is_calibrated = False

        val_probs = self._predict_probs_matrix(X_val)
        best_threshold = 0.5
        best_f1 = -1.0
        for candidate in np.linspace(0.25, 0.75, 21):
            preds = (val_probs >= candidate).astype(int)
            score = f1_score(y_val, preds, zero_division=0)
            if score > best_f1:
                best_f1 = score
                best_threshold = float(round(candidate, 3))

        self.threshold = best_threshold
        test_probs = self._predict_probs_matrix(X_test)
        test_preds = (test_probs >= self.threshold).astype(int)

        cm = confusion_matrix(y_test, test_preds, labels=[0, 1])
        roc_auc = (
            float(roc_auc_score(y_test, test_probs))
            if len(np.unique(y_test)) == 2
            else None
        )
        brier = float(brier_score_loss(y_test, test_probs)) if len(np.unique(y_test)) == 2 else None

        # Collect honest error analysis samples (false positives & false negatives)
        error_samples: list[dict[str, Any]] = []
        for idx in range(len(test_df)):
            actual = int(y_test[idx])
            pred = int(test_preds[idx])
            if actual != pred and len(error_samples) < 8:
                error_samples.append(
                    {
                        "error_type": "false_positive" if pred == 1 else "false_negative",
                        "actual_label": actual,
                        "predicted_prob": round(float(test_probs[idx]), 4),
                        "snippet": str(test_df.iloc[idx]["content"])[:160],
                    }
                )

        self.version_tag = version_tag
        self.metrics = {
            "split_strategy": "reviewer_aware_group_shuffle_70_15_15",
            "train_rows": int(len(train_df)),
            "val_rows": int(len(val_df)),
            "test_rows": int(len(test_df)),
            "threshold": self.threshold,
            "val_best_f1": round(float(best_f1), 4),
            "precision": round(float(precision_score(y_test, test_preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, test_preds, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_test, test_preds, zero_division=0)), 4),
            "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
            "brier_score": round(brier, 4) if brier is not None else None,
            "confusion_matrix": {
                "tn": int(cm[0, 0]),
                "fp": int(cm[0, 1]),
                "fn": int(cm[1, 0]),
                "tp": int(cm[1, 1]),
            },
            "is_calibrated": self.is_calibrated,
            "error_analysis_samples": error_samples,
            "distilbert_evaluation_note": (
                f"Skipped DistilBERT fine-tuning on current host ({platform.machine()}, CPU-only / 4GB RAM constraint). "
                "TF-IDF + Calibrated LogReg + all-MiniLM-L6-v2 embeddings + XGBoost provides reproducible CPU inference."
            ),
        }

        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "vectorizer": self.vectorizer,
                "base_clf": self.base_clf,
                "calibrated_clf": self.calibrated_clf,
                "threshold": self.threshold,
                "is_calibrated": self.is_calibrated,
                "metrics": self.metrics,
                "version_tag": self.version_tag,
            },
            artifact_path,
        )
        return self.metrics

    def load(self, artifact_path: Path) -> bool:
        if not artifact_path.exists():
            return False
        payload = joblib.load(artifact_path)
        self.vectorizer = payload["vectorizer"]
        self.base_clf = payload["base_clf"]
        self.calibrated_clf = payload.get("calibrated_clf")
        self.threshold = float(payload.get("threshold", 0.5))
        self.is_calibrated = bool(payload.get("is_calibrated", False))
        self.metrics = payload.get("metrics", {})
        self.version_tag = str(payload.get("version_tag", "loaded"))
        return True

    def _predict_probs_matrix(self, X: Any) -> np.ndarray:
        if self.calibrated_clf is not None:
            return self.calibrated_clf.predict_proba(X)[:, 1]
        if self.base_clf is not None:
            return self.base_clf.predict_proba(X)[:, 1]
        raise RuntimeError("Text classifier is not trained or loaded.")

    def predict(self, text: str) -> TextModelPrediction:
        """Predict suspicious probability and extract top TF-IDF linear terms."""
        if self.vectorizer is None or self.base_clf is None:
            raise RuntimeError("BaselineTextClassifier must be trained or loaded before predict().")

        norm = normalize_text(text)
        X = self.vectorizer.transform([norm])
        prob = float(self._predict_probs_matrix(X)[0])

        # Extract top contributing n-grams from base logistic regression coefficients
        feature_names = self.vectorizer.get_feature_names_out()
        coefs = self.base_clf.coef_[0]
        row = X.tocoo()
        contributions = []
        for col_idx, val in zip(row.col, row.data):
            impact = float(val * coefs[col_idx])
            contributions.append((abs(impact), feature_names[col_idx], impact))
        contributions.sort(reverse=True, key=lambda item: item[0])

        top_terms = [
            {
                "term": term,
                "contribution": round(impact, 4),
                "direction": "suspicious" if impact > 0 else "genuine",
            }
            for _, term, impact in contributions[:6]
        ]

        return TextModelPrediction(
            suspicious_probability=round(prob, 4),
            predicted_suspicious=bool(prob >= self.threshold),
            is_calibrated=self.is_calibrated,
            threshold_used=self.threshold,
            top_contributing_terms=top_terms,
        )
