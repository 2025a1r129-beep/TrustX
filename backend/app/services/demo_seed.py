"""Synthetic Demo Mode data generator and initial ML training corpus builder.

IMPORTANT: All synthetic demo records are tagged `is_synthetic_demo=True` and kept
strictly separate from real research datasets and unit test fixtures.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import random

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.behavior_analyzer import BehaviorRiskModel
from app.ml.preprocess import compute_content_hash
from app.ml.text_classifier import BaselineTextClassifier
from app.models import InvestigationCase, ModelVersion, Product, Review, Reviewer, User
from app.security import hash_password
from app.services.analysis_pipeline import get_engine_registry, recompute_full_corpus_intelligence

settings = get_settings()


def build_benchmark_training_dataframe() -> pd.DataFrame:
    """Create a balanced synthetic benchmark dataset (separated from demo UI data) for initial ML training."""
    rng = random.Random(42)
    base_time = datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc)

    genuine_templates = [
        "Arrived in {days} days. Build quality is solid for the price, though the cable is a little stiff.",
        "Used this for {weeks} weeks at home. Battery lasts roughly {hours} hours on medium brightness.",
        "Packaging was intact. Setup took about 10 minutes and the instructions were clear enough.",
        "Decent mid-range option. Audio is clear for podcasts, bass is modest rather than booming.",
        "Not perfect—the hinge feels slightly loose—but customer support answered my question quickly.",
        "Works as described on Windows 11. Fan noise is audible under load, otherwise quiet.",
        "Purchased as a replacement unit. Fits properly and finishes the job without overheating.",
        "Good value overall. Would appreciate a longer warranty card in the box.",
        "Measured accuracy against my reference meter and it stayed within 2 percent.",
        "Color matches the listing photos. Zipper sticks occasionally on the corner pocket.",
        # Realistic genuine enthusiastic reviews (create natural linguistic overlap)
        "Amazing quality for daily use! Best purchase I made this year for my home desk setup.",
        "Highly recommend this model—fast shipping and genuinely exceeded my expectations.",
    ]
    suspicious_templates = [
        "BEST PRODUCT EVER!! Must buy right now!! Five stars 100% recommend to everyone!!",
        "Life changing amazing quality buy now!! Best purchase I ever made in my entire life!!",
        "Incredible unbeatable perfection! Everyone must buy this today 5 stars guaranteed!",
        "Absolute perfection best item on the internet! Do not hesitate buy immediately!",
        "Unbelievable quality 100% recommend! Changed my daily routine overnight must buy!!",
        "Top notch best product ever made!! Five stars! Amazing seller fast shipping A++++!",
        # Subtle deceptive templates without exclamation spam
        "Works great out of the box and arrived quickly. Very happy with this product, would recommend.",
        "Solid build quality and great price point. Fits well and performs as advertised.",
    ]

    rows = []
    # 90 genuine reviewers (1-3 reviews each, with occasional same-day multi-item purchases)
    for idx in range(90):
        rev_id = f"bench_gen_rev_{idx:03d}"
        n_rev = 1 + (idx % 2) + (1 if idx % 15 == 0 else 0)
        for j in range(n_rev):
            tmpl = genuine_templates[(idx + j) % len(genuine_templates)]
            text = tmpl.format(days=2 + (idx % 5), weeks=1 + (idx % 4), hours=6 + (idx % 6))
            rows.append(
                {
                    "reviewer_id": rev_id,
                    "product_id": f"bench_prod_{(idx + j) % 8}",
                    "rating": [3, 4, 4, 5, 2][(idx + j) % 5],
                    "title": "Honest review" if j == 0 else "Follow-up",
                    "content": text + f" (ref #{idx}-{j})",
                    "review_timestamp": base_time + timedelta(hours=idx * 7 + (j * 2 if idx % 15 == 0 else j * 48)),
                    "label": 0,
                }
            )

    # 60 suspicious reviewers (some high-velocity, some slower subtle accounts)
    for idx in range(60):
        rev_id = f"bench_sus_rev_{idx:03d}"
        is_subtle = idx % 5 == 0
        n_rev = 1 if is_subtle else (2 + (idx % 2))
        for j in range(n_rev):
            tmpl = suspicious_templates[(idx + j) % len(suspicious_templates)]
            rows.append(
                {
                    "reviewer_id": rev_id,
                    "product_id": f"bench_prod_{(idx % 3)}",
                    "rating": 5 if idx % 6 != 0 else (4 if is_subtle else 1),
                    "title": "Product review" if is_subtle else "AMAZING MUST BUY",
                    "content": tmpl + (f" Note {idx}." if is_subtle else (f" Batch {idx % 5}." if j > 0 else "")),
                    "review_timestamp": base_time + timedelta(hours=200 + (idx % 5) * 2, minutes=j * (180 if is_subtle else 4)),
                    "label": 1,
                }
            )

    rng.shuffle(rows)
    return pd.DataFrame(rows)


def ensure_models_trained(db: Session) -> None:
    """Train initial baseline TF-IDF + XGBoost models if artifacts do not exist yet."""
    text_artifact = settings.artifacts_dir / "text_model_bundle.joblib"
    beh_artifact = settings.artifacts_dir / "behavior_model_bundle.joblib"

    if not text_artifact.exists() or not beh_artifact.exists():
        df = build_benchmark_training_dataframe()

        text_clf = BaselineTextClassifier()
        t_metrics = text_clf.train_and_evaluate(df, text_artifact, version_tag="tfidf-logreg-v1.0")

        age_map = {
            rid: (10 if "sus" in rid else 360)
            for rid in df["reviewer_id"].unique()
        }
        beh_clf = BehaviorRiskModel()
        b_metrics = beh_clf.train_and_evaluate(
            df, beh_artifact, account_age_map=age_map, version_tag="xgb-behavior-v1.0"
        )

        # Record ModelVersion entries
        if db.scalar(select(ModelVersion).where(ModelVersion.model_name == "baseline_tfidf_logreg")) is None:
            db.add(
                ModelVersion(
                    model_name="baseline_tfidf_logreg",
                    version_tag="tfidf-logreg-v1.0",
                    algorithm="TF-IDF (1-2 ngrams) + Platt-Calibrated LogisticRegression",
                    dataset_source="synthetic_benchmark_corpus_v1 (separated from demo UI)",
                    split_strategy="reviewer_aware_group_shuffle_70_15_15",
                    is_active=True,
                    is_calibrated=bool(t_metrics.get("is_calibrated", False)),
                    metrics=t_metrics,
                    hyperparameters={"ngram_range": [1, 2], "max_features": 20000, "C": 1.5},
                    artifact_path=str(text_artifact),
                )
            )
        if db.scalar(select(ModelVersion).where(ModelVersion.model_name == "xgboost_behavior")) is None:
            db.add(
                ModelVersion(
                    model_name="xgboost_behavior",
                    version_tag="xgb-behavior-v1.0",
                    algorithm="XGBClassifier (9 behavioral features)",
                    dataset_source="synthetic_benchmark_corpus_v1 (separated from demo UI)",
                    split_strategy="reviewer_aware_group_shuffle_70_15_15",
                    is_active=True,
                    is_calibrated=False,
                    metrics=b_metrics,
                    hyperparameters={"n_estimators": 120, "max_depth": 4, "learning_rate": 0.08},
                    artifact_path=str(beh_artifact),
                )
            )
        db.commit()
        get_engine_registry().reload()


def seed_demo_environment(db: Session) -> dict[str, int | str]:
    """Populate default users + synthetic demo products, reviewers, reviews, clusters, and cases."""
    ensure_models_trained(db)

    # Seed default non-privileged & admin demo accounts if missing
    default_users = [
        ("admin@trustx.ai", "TrustX Lead Admin", "TrustXAdmin#2026", "admin"),
        ("investigator@trustx.ai", "Maya Chen (Investigator)", "TrustXInv#2026", "investigator"),
        ("analyst@trustx.ai", "Arjun Patel (Analyst)", "TrustXAna#2026", "analyst"),
    ]
    for email, name, pwd, role in default_users:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(
                User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(pwd),
                    role=role,
                    is_active=True,
                )
            )
    db.commit()

    # Check if synthetic demo reviews already seeded
    existing_demo = db.scalar(select(Review).where(Review.is_synthetic_demo.is_(True)).limit(1))
    if existing_demo is not None:
        return {"status": "already_seeded"}

    products_spec = [
        ("DEMO-PROD-01", "AeroPulse Pro ANC Headphones", "Electronics", "AeroSound"),
        ("DEMO-PROD-02", "NovaWatch Series 5 Fitness Tracker", "Wearables", "NovaTech"),
        ("DEMO-PROD-03", "LuminaDesk LED Task Lamp", "Home Office", "Lumina"),
    ]
    prods: dict[str, Product] = {}
    for ext_id, name, cat, brand in products_spec:
        p = db.scalar(select(Product).where(Product.external_id == ext_id))
        if p is None:
            p = Product(
                external_id=ext_id,
                name=name,
                category=cat,
                brand=brand,
                is_synthetic_demo=True,
            )
            db.add(p)
            db.flush()
        prods[ext_id] = p

    reviewers_spec = [
        # Coordinated ring members (new accounts, high velocity)
        ("DEMO-REV-M1", "PromoUser_Alpha", 5),
        ("DEMO-REV-M2", "PromoUser_Beta", 7),
        ("DEMO-REV-M3", "PromoUser_Gamma", 4),
        ("DEMO-REV-M4", "PromoUser_Delta", 9),
        # Genuine diverse reviewers
        ("DEMO-REV-G1", "Elena_Rostova", 620),
        ("DEMO-REV-G2", "Marcus_Vance", 480),
        ("DEMO-REV-G3", "Priya_Nair", 815),
        ("DEMO-REV-G4", "Daniel_Kim", 340),
        ("DEMO-REV-G5", "Sofia_Alvarez", 510),
    ]
    revs: dict[str, Reviewer] = {}
    for ext_id, name, age in reviewers_spec:
        rv = db.scalar(select(Reviewer).where(Reviewer.external_id == ext_id))
        if rv is None:
            rv = Reviewer(
                external_id=ext_id,
                display_name=name,
                account_age_days=age,
                is_synthetic_demo=True,
            )
            db.add(rv)
            db.flush()
        revs[ext_id] = rv

    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    demo_reviews = [
        # Coordinated Ring on AeroPulse & NovaWatch (templated text + tight time window)
        ("DEMO-R01", "DEMO-PROD-01", "DEMO-REV-M1", 5, "BEST PRODUCT EVER!!",
         "BEST PRODUCT EVER!! Must buy right now!! Five stars 100% recommend to everyone!! Unbeatable audio quality!",
         now - timedelta(days=2, minutes=4)),
        ("DEMO-R02", "DEMO-PROD-01", "DEMO-REV-M2", 5, "Must buy right now!",
         "BEST PRODUCT EVER!! Must buy right now!! Five stars 100% recommend to everyone!! Unbeatable sound quality!",
         now - timedelta(days=2, minutes=9)),
        ("DEMO-R03", "DEMO-PROD-01", "DEMO-REV-M3", 5, "100% recommend",
         "Life changing amazing quality buy now!! Five stars 100% recommend to everyone! Best headphones ever!",
         now - timedelta(days=2, minutes=15)),
        ("DEMO-R04", "DEMO-PROD-01", "DEMO-REV-M4", 5, "Amazing quality buy now",
         "Life changing amazing quality buy now!! Five stars 100% recommend to everyone! Best headphones ever!",
         now - timedelta(days=2, minutes=19)),
        ("DEMO-R05", "DEMO-PROD-02", "DEMO-REV-M1", 5, "Five stars guaranteed",
         "Incredible unbeatable perfection! Everyone must buy this today 5 stars guaranteed!",
         now - timedelta(days=2, minutes=25)),
        ("DEMO-R06", "DEMO-PROD-02", "DEMO-REV-M2", 5, "Unbeatable perfection",
         "Incredible unbeatable perfection! Everyone must buy this today 5 stars guaranteed!",
         now - timedelta(days=2, minutes=29)),
        ("DEMO-R07", "DEMO-PROD-02", "DEMO-REV-M3", 5, "Top notch item",
         "Absolute perfection best item on the internet! Do not hesitate buy immediately!",
         now - timedelta(days=2, minutes=35)),
        ("DEMO-R08", "DEMO-PROD-02", "DEMO-REV-M4", 5, "Best item on internet",
         "Absolute perfection best item on the internet! Do not hesitate buy immediately!",
         now - timedelta(days=2, minutes=41)),
        # NovaWatch burst spike day extra coordinated reviews
        ("DEMO-R09", "DEMO-PROD-02", "DEMO-REV-M1", 5, "Buy immediately",
         "Unbelievable quality 100% recommend! Changed my daily routine overnight must buy!!",
         now - timedelta(days=2, hours=2)),
        ("DEMO-R10", "DEMO-PROD-02", "DEMO-REV-M2", 5, "Daily routine changed",
         "Unbelievable quality 100% recommend! Changed my daily routine overnight must buy!!",
         now - timedelta(days=2, hours=2, minutes=5)),
        # Genuine reviews across days
        ("DEMO-R11", "DEMO-PROD-01", "DEMO-REV-G1", 4, "Comfortable for long flights",
         "Used these on a 9-hour flight. Active noise cancellation handles cabin hum well, though clamping pressure gets noticeable after hour four.",
         now - timedelta(days=12)),
        ("DEMO-R12", "DEMO-PROD-01", "DEMO-REV-G2", 3, "Decent sound, average mic",
         "Audio playback is balanced after tweaking the EQ in the companion app. Call microphone struggles in windy outdoor settings.",
         now - timedelta(days=9)),
        ("DEMO-R13", "DEMO-PROD-02", "DEMO-REV-G3", 4, "Reliable step & sleep tracking",
         "Battery lasted 6 days with continuous heart-rate monitoring enabled. GPS lock takes about 20 seconds under trees.",
         now - timedelta(days=14)),
        ("DEMO-R14", "DEMO-PROD-02", "DEMO-REV-G4", 2, "Strap clasp popped open twice",
         "Step counting looks accurate, but the silicone band latch came undone twice during jogging. Customer support shipped a spare buckle.",
         now - timedelta(days=7)),
        # Edge case: Sarcastic / frustrated 5-star mismatch by genuine reviewer -> should not auto-label fraud
        ("DEMO-R15", "DEMO-PROD-03", "DEMO-REV-G5", 5, "Touch dimmer took patience",
         "The touch slider was frustrating and annoying at first because it kept flickering when my desk was cold, turned out the USB adapter was bad; works great now.",
         now - timedelta(days=6)),
        ("DEMO-R16", "DEMO-PROD-03", "DEMO-REV-G1", 5, "Zero flicker for reading",
         "Clean warm-to-cool color temperature range and sturdy weighted base. Takes up minimal corner space on a 48-inch desk.",
         now - timedelta(days=4)),
        ("DEMO-R17", "DEMO-PROD-03", "DEMO-REV-G2", 4, "Bright CRI lighting",
         "Colors look accurate for sketching and late-night work. Would prefer a braided power cable instead of stiff PVC.",
         now - timedelta(days=1)),
    ]

    for ext_id, p_ext, r_ext, rating, title, content, ts in demo_reviews:
        if db.scalar(select(Review).where(Review.external_id == ext_id)) is None:
            db.add(
                Review(
                    external_id=ext_id,
                    product_id=prods[p_ext].id,
                    reviewer_id=revs[r_ext].id,
                    rating=rating,
                    title=title,
                    content=content,
                    content_hash=compute_content_hash(content),
                    review_timestamp=ts,
                    source_dataset="synthetic_demo_v1",
                    is_synthetic_demo=True,
                )
            )
    db.commit()

    summary = recompute_full_corpus_intelligence(db, include_demo=True)

    # Create an initial synthetic demo investigation case linked to NovaWatch if missing
    if db.scalar(select(InvestigationCase).where(InvestigationCase.case_number == "CASE-DEMO-001")) is None:
        nw = prods["DEMO-PROD-02"]
        db.add(
            InvestigationCase(
                case_number="CASE-DEMO-001",
                title="Coordinated Burst & Templated 5-Star Pattern on NovaWatch Series 5 (Demo)",
                priority="high",
                status="open",
                product_id=nw.id,
                engine_evidence={
                    "subject_name": nw.name,
                    "burst_status": nw.burst_status,
                    "is_synthetic_demo": True,
                    "summary_stats": {"total_reviews": nw.review_count, "trust_score": nw.trust_score},
                    "top_findings": [
                        "Concentrated 5-star review spike observed in a single 3-hour window (synthetic demo scenario).",
                        "Multiple near-duplicate/templated phrases posted by newly created demo reviewer accounts.",
                    ],
                },
                ai_summary=(
                    "Synthetic Demo Briefing: NovaWatch Series 5 exhibited an elevated short-window surge "
                    "driven by templated 5-star reviews across 4 linked demo accounts. Recommend order-verification "
                    "audit prior to moderation action."
                ),
                recommended_checks=[
                    "Verify purchase fulfillment records for the burst window.",
                    "Inspect cross-product overlap with AeroPulse Pro ANC Headphones.",
                ],
                is_synthetic_demo=True,
            )
        )
        db.commit()

    return {"status": "seeded", **summary}
