# TRUSTX AI — PostgreSQL Database Schema

Engine: **PostgreSQL 16** (managed via SQLAlchemy 2.0 + Alembic migrations).

## Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ investigation_cases : "assigned_to / resolved_by"
    users ||--o{ audit_logs : "performs"
    products ||--o{ reviews : "receives"
    reviewers ||--o{ reviews : "writes"
    reviews ||--o| review_analysis : "evaluated_by"
    reviews ||--o{ similarity_results : "source_or_target"
    reviewers ||--o| behaviour_metrics : "summarized_by"
    fraud_clusters ||--o{ investigation_cases : "linked_to"
    products ||--o{ investigation_cases : "subject_of"
```

## Tables (11 Core Tables)

1. **`users`**
   - `id` (UUID PK), `email` (UNIQUE, indexed), `full_name`, `hashed_password` (Argon2id), `role` (`admin` | `investigator` | `analyst`), `is_active`, `created_at`, `last_login_at`
2. **`products`**
   - `id` (UUID PK), `external_id` (UNIQUE), `name`, `category`, `brand`, `average_rating`, `review_count`, `trust_score` (0-100), `burst_status`, `is_synthetic_demo`, `created_at`, `updated_at`
3. **`reviewers`**
   - `id` (UUID PK), `external_id` (UNIQUE), `display_name`, `account_age_days`, `total_reviews`, `average_rating`, `risk_indicator` (0-100), `is_synthetic_demo`, `created_at`, `updated_at`
4. **`reviews`**
   - `id` (UUID PK), `external_id` (UNIQUE nullable), `product_id` (FK -> `products.id`), `reviewer_id` (FK -> `reviewers.id`), `rating` (CHECK 1..5), `title`, `content`, `content_hash` (SHA-256 normalized text, indexed), `review_timestamp` (indexed), `source_dataset`, `ground_truth_label` (nullable noisy proxy), `is_synthetic_demo`, `created_at`
5. **`review_analysis`**
   - `id` (UUID PK), `review_id` (FK UNIQUE -> `reviews.id`), `text_model_score`, `text_score_calibrated` (BOOLEAN), `similarity_score`, `behavior_score`, `sentiment_polarity`, `rating_sentiment_mismatch`, `temporal_burst_score`, `network_cluster_score`, `composite_risk_score` (0-100), `verdict` (`suspicious` | `likely_genuine` | `inconclusive`), `signal_contributions` (JSONB), `evidence_summary` (JSONB), `model_version_id` (FK -> `model_versions.id`), `analyzed_at`
6. **`similarity_results`**
   - `id` (UUID PK), `review_a_id` (FK -> `reviews.id`), `review_b_id` (FK -> `reviews.id`), `cosine_similarity` (FLOAT), `is_exact_duplicate` (BOOLEAN), `match_type` (`exact` | `near_duplicate` | `semantic_template`), `detected_at` — UNIQUE constraint `(review_a_id, review_b_id)`
7. **`behaviour_metrics`**
   - `id` (UUID PK), `reviewer_id` (FK UNIQUE -> `reviewers.id`), `review_frequency_per_day`, `rating_entropy`, `extreme_rating_ratio`, `avg_review_length`, `length_variance`, `duplicate_ratio`, `min_inter_review_minutes`, `burst_participation_count`, `xgboost_behavior_score`, `anomaly_flags` (JSONB), `computed_at`
8. **`fraud_clusters`**
   - `id` (UUID PK), `cluster_code` (UNIQUE), `cluster_type` (`review_mafia_community` | `template_ring` | `burst_cohort`), `reviewer_ids` (JSONB), `product_ids` (JSONB), `review_ids` (JSONB), `edge_count`, `density`, `avg_similarity`, `cluster_risk_score` (0-100), `evidence` (JSONB), `status` (`open` | `under_review` | `resolved` | `dismissed`), `is_synthetic_demo`, `detected_at`
9. **`investigation_cases`**
   - `id` (UUID PK), `case_number` (UNIQUE), `title`, `priority` (`low` | `medium` | `high` | `critical`), `status` (`open` | `in_progress` | `resolved` | `dismissed`), `product_id` (FK nullable), `cluster_id` (FK nullable), `assigned_to` (FK nullable -> `users.id`), `resolved_by` (FK nullable -> `users.id`), `engine_evidence` (JSONB), `ai_summary` (TEXT), `recommended_checks` (JSONB), `resolution_notes` (TEXT), `is_synthetic_demo`, `created_at`, `updated_at`, `resolved_at`
10. **`audit_logs`**
    - `id` (UUID PK), `user_id` (FK nullable -> `users.id`), `action`, `resource_type`, `resource_id`, `ip_address`, `user_agent`, `status_code`, `details` (JSONB), `created_at` (indexed)
11. **`model_versions`**
    - `id` (UUID PK), `model_name`, `version_tag`, `algorithm`, `dataset_source`, `split_strategy`, `is_active`, `is_calibrated`, `metrics` (JSONB: precision, recall, f1, roc_auc, confusion_matrix, threshold), `hyperparameters` (JSONB), `artifact_path`, `trained_at`

## Indexes & Constraints
- B-tree indexes on `reviews(product_id, review_timestamp)`, `reviews(reviewer_id)`, `reviews(content_hash)`, `review_analysis(verdict, composite_risk_score)`, `similarity_results(cosine_similarity)`, `audit_logs(created_at, user_id)`.
- Foreign keys use `ON DELETE CASCADE` for dependent analysis rows and `ON DELETE SET NULL` for audit/assignment links.
