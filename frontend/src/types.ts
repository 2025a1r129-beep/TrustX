export type UserRole = 'admin' | 'investigator' | 'analyst';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  last_login_at?: string | null;
}

export interface SignalContribution {
  signal: string;
  raw_score: number;
  weight: number;
  weighted_contribution: number;
  calibrated: boolean;
  explanation: string;
}

export interface ReviewAnalysisResult {
  review_id?: string | null;
  verdict: 'suspicious' | 'likely_genuine' | 'inconclusive';
  composite_risk_score: number;
  score_type: string;
  text_model_score: number;
  text_score_calibrated: boolean;
  similarity_score: number;
  behavior_score: number;
  sentiment_polarity: number;
  rating_sentiment_mismatch: number;
  temporal_burst_score: number;
  network_cluster_score: number;
  signal_contributions: SignalContribution[];
  evidence_summary: string[];
  matched_similar_reviews?: Array<{
    review_id: string;
    cosine_similarity: number;
    is_exact_duplicate: boolean;
    match_type: string;
    snippet: string;
  }>;
}

export interface ReviewRecord {
  id: string;
  external_id: string | null;
  product_id: string;
  product_name: string;
  reviewer_id: string;
  reviewer_name: string;
  rating: number;
  title: string;
  content: string;
  review_timestamp: string;
  source_dataset: string;
  is_synthetic_demo: boolean;
  verdict: string | null;
  composite_risk_score: number | null;
  similarity_score: number | null;
  behavior_score: number | null;
  rating_sentiment_mismatch: number | null;
  evidence_summary: string[];
}

export interface ProductItem {
  id: string;
  external_id: string;
  name: string;
  category: string;
  brand: string;
  average_rating: number;
  review_count: number;
  trust_score: number;
  burst_status: string;
  suspicious_count: number;
  inconclusive_count: number;
  is_synthetic_demo: boolean;
}

export interface ReviewerItem {
  id: string;
  external_id: string;
  display_name: string;
  account_age_days: number;
  total_reviews: number;
  average_rating: number;
  risk_indicator: number;
  is_synthetic_demo: boolean;
  behavior_metrics: {
    review_frequency_per_day: number;
    rating_entropy: number;
    extreme_rating_ratio: number;
    duplicate_ratio: number;
    min_inter_review_minutes: number;
    burst_participation_count: number;
    xgboost_behavior_score: number;
    anomaly_flags: string[];
  };
}

export interface FraudClusterItem {
  id: string;
  cluster_code: string;
  cluster_type: string;
  reviewer_ids: string[];
  reviewer_names: string[];
  product_ids: string[];
  product_names: string[];
  review_count: number;
  edge_count: number;
  density: number;
  avg_similarity: number;
  cluster_risk_score: number;
  evidence: Record<string, unknown>;
  status: string;
  is_synthetic_demo: boolean;
  detected_at: string;
}

export interface NetworkGraphPayload {
  nodes: Array<{
    id: string;
    node_type: 'reviewer' | 'product' | 'review';
    entity_id: string;
    label: string;
    degree: number;
    rating?: number;
    risk_score?: number;
  }>;
  edges: Array<{
    source: string;
    target: string;
    edge_type: string;
    weight: number;
    match_type?: string;
  }>;
  stats: {
    node_count: number;
    edge_count: number;
    coordination_edges?: number;
    detected_clusters: number;
  };
}

export interface InvestigationCaseItem {
  id: string;
  case_number: string;
  title: string;
  priority: string;
  status: string;
  product_id: string | null;
  cluster_id: string | null;
  engine_evidence: Record<string, unknown>;
  ai_summary: string;
  recommended_checks: string[];
  resolution_notes: string;
  is_synthetic_demo: boolean;
  created_at: string;
  resolved_at: string | null;
}

export interface ModelVersionItem {
  id: string;
  model_name: string;
  version_tag: string;
  algorithm: string;
  dataset_source: string;
  split_strategy: string;
  is_active: boolean;
  is_calibrated: boolean;
  metrics: {
    precision?: number;
    recall?: number;
    f1_score?: number;
    roc_auc?: number | null;
    brier_score?: number | null;
    threshold?: number;
    confusion_matrix?: { tn: number; fp: number; fn: number; tp: number };
    distilbert_evaluation_note?: string;
    error_analysis_samples?: Array<{
      error_type: string;
      actual_label: number;
      predicted_prob: number;
      snippet: string;
    }>;
  };
  trained_at: string;
}
