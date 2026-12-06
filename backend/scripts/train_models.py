"""CLI script for reproducible dataset inspection, preprocessing, and ML model training."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.database import SessionLocal
from app.ml.behavior_analyzer import BehaviorRiskModel
from app.ml.preprocess import (
    inspect_dataframe,
    load_amazon_reviews_jsonl,
    load_yelpchi_csv,
    preprocess_reviews_df,
)
from app.ml.text_classifier import BaselineTextClassifier
from app.models import ModelVersion
from app.services.demo_seed import build_benchmark_training_dataframe


def main() -> None:
    parser = argparse.ArgumentParser(description="TRUSTX AI Reproducible ML Training Pipeline")
    parser.add_argument("--source", choices=["benchmark", "yelpchi", "amazon_unlabelled"], default="benchmark")
    parser.add_argument("--input-path", type=str, default="")
    parser.add_argument("--limit", type=int, default=5000)
    args = parser.parse_args()

    settings = get_settings()

    if args.source == "benchmark":
        raw_df = build_benchmark_training_dataframe()
        dataset_name = "synthetic_benchmark_corpus_v1"
    elif args.source == "yelpchi":
        if not args.input_path:
            raise SystemExit("--input-path is required for yelpchi CSV.")
        raw_df = load_yelpchi_csv(Path(args.input_path), limit=args.limit)
        dataset_name = "yelpchi_proxy_labelled"
    else:
        if not args.input_path:
            raise SystemExit("--input-path is required for amazon_unlabelled JSONL.")
        raw_df = load_amazon_reviews_jsonl(Path(args.input_path), limit=args.limit)
        dataset_name = "amazon_reviews_2023_unlabelled"

    report = inspect_dataframe(raw_df)
    print("Dataset Inspection Report:")
    print(json.dumps(report.__dict__, indent=2, default=str))

    cleaned_df = preprocess_reviews_df(raw_df, drop_exact_duplicates=True)
    print(f"Preprocessed rows after cleaning & exact-dedup: {len(cleaned_df)}")

    if not report.has_labels:
        print("Unlabelled dataset detected: skipping supervised training (no fake labels fabricated).")
        return

    text_artifact = settings.artifacts_dir / "text_model_bundle.joblib"
    beh_artifact = settings.artifacts_dir / "behavior_model_bundle.joblib"

    text_clf = BaselineTextClassifier()
    t_metrics = text_clf.train_and_evaluate(cleaned_df, text_artifact, version_tag=f"tfidf-{args.source}")

    beh_clf = BehaviorRiskModel()
    b_metrics = beh_clf.train_and_evaluate(cleaned_df, beh_artifact, version_tag=f"xgb-{args.source}")

    print("\nBaseline Text Classifier Metrics:")
    print(json.dumps(t_metrics, indent=2))
    print("\nXGBoost Behavior Classifier Metrics:")
    print(json.dumps(b_metrics, indent=2))

    with SessionLocal() as db:
        db.query(ModelVersion).update({"is_active": False})
        db.add(
            ModelVersion(
                model_name="baseline_tfidf_logreg",
                version_tag=f"tfidf-{args.source}-{len(cleaned_df)}",
                algorithm="TF-IDF + Platt-Calibrated LogisticRegression",
                dataset_source=dataset_name,
                split_strategy="reviewer_aware_group_shuffle_70_15_15",
                is_active=True,
                is_calibrated=bool(t_metrics.get("is_calibrated", False)),
                metrics=t_metrics,
                hyperparameters={"max_features": 20000, "ngram_range": [1, 2]},
                artifact_path=str(text_artifact),
            )
        )
        db.add(
            ModelVersion(
                model_name="xgboost_behavior",
                version_tag=f"xgb-{args.source}-{len(cleaned_df)}",
                algorithm="XGBClassifier",
                dataset_source=dataset_name,
                split_strategy="reviewer_aware_group_shuffle_70_15_15",
                is_active=True,
                is_calibrated=False,
                metrics=b_metrics,
                hyperparameters={"n_estimators": 120, "max_depth": 4},
                artifact_path=str(beh_artifact),
            )
        )
        db.commit()


if __name__ == "__main__":
    main()
