// These mirror the response models in services/api/app/schemas.

export type Origin = "manual" | "replay";

export interface ModelSummary {
  name: string;
  title: string;
  family: "baseline" | "trees" | "deep_learning";
  learning: "baseline" | "supervised" | "anomaly";
  uses_ttl: boolean;
  file_available: boolean;
  loaded: boolean;
  role: "detector" | "anomaly_detector" | null;
  matches_report: boolean | null;
}

export interface HostCheck {
  attacker_machines: number;
  other_machines: number;
}

export interface SplitScores {
  detection: {
    precision: number;
    recall: number;
    false_positive_rate: number;
    false_positives: number;
    false_negatives: number;
    pr_auc: number;
  };
  accuracy: number | null;
  macro_f1: number | null;
  calibration_error: number | null;
  per_class: Record<
    string,
    { precision: number; recall: number; f1: number; flows: number }
  > | null;
  confusion_matrix: {
    classes: string[];
    rows_actual_columns_predicted: number[][];
  } | null;
}

export interface ModelDetail extends ModelSummary {
  train_seconds: number;
  host_check: HostCheck | null;
  test: SplitScores;
}

export interface DetectorRow {
  name: string;
  title: string;
  family: ModelSummary["family"];
  learning: ModelSummary["learning"];
  scored_on: "flows" | "windows";
  precision: number;
  recall: number;
  false_positive_rate: number;
  pr_auc: number;
  macro_f1: number | null;
  host_check: HostCheck | null;
}

export interface ModelComparison {
  dataset: string;
  max_false_positive_rate: number;
  notes: string[];
  detectors: DetectorRow[];
  forecasting: {
    horizon_minutes: number;
    test_forecasts: number;
    models: {
      name: string;
      mae: number;
      rmse: number;
      high_risk_precision: number;
      high_risk_recall: number;
    }[];
  };
}

export interface Prediction {
  is_attack: boolean;
  attack_type: string | null;
  attack_probability: number;
}

export type FlowFeatures = Record<string, number | string | null>;

export interface RecordedFlow {
  position: number;
  recorded_at: string;
  actual_type: string | null;
  features: FlowFeatures;
}

export interface RecordedFlows {
  flows: RecordedFlow[];
  next_start: number | null;
}

export interface ReplayInfo {
  available: boolean;
  source: string;
  flows: number;
}

export interface ReplayStep {
  judged: { flow: RecordedFlow; prediction: Prediction }[];
  next_start: number | null;
  stored: boolean;
}

export interface ForecastReplay {
  horizon_minutes: number;
  high_risk_threshold: number;
  points: {
    made_at: string;
    forecast: number;
    actual: number;
    last_period: number;
  }[];
}

export interface DetectionRecord extends Prediction {
  id: number;
  created_at: string;
  origin: Origin;
  detector: string;
  proto: string;
  service: string;
  state: string;
  dur: number;
  sbytes: number;
  dbytes: number;
}

export interface DetectionPage {
  items: DetectionRecord[];
  next_before_id: number | null;
}

export interface DetectionSummary {
  flows: number;
  attacks: number;
  attacks_by_type: Record<string, number>;
  first_at: string | null;
  last_at: string | null;
}

export interface AnomalyResponse {
  detector: string;
  threshold: number;
  flows: number;
  anomalies: number;
  results: { is_anomaly: boolean; score: number }[];
  note: string;
}

export interface Explanation {
  prediction: Prediction;
  explained_class: string;
  base_score: number;
  raw_score: number;
  contributions: { feature: string; value: string | number; shap: number }[];
  other_features_shap: number;
  note: string;
}

export interface GlobalExplanation {
  model: string;
  flows_per_group: number;
  mean_absolute_shap_by_class: Record<string, Record<string, number>>;
}

export interface DatasetSummary {
  name: string;
  test_start: string;
  exact_duplicates_removed: number;
  features: string[];
  splits: Record<
    string,
    { rows: number; attack_rate: number; categories: Record<string, number> }
  >;
}

export interface CsvCheck {
  filename: string;
  row_count: number;
  column_count: number;
  columns: string[];
}

export interface CsvAnalysis {
  filename: string;
  dataset: {
    total_rows: number;
    valid_rows: number;
    invalid_rows: number;
    validation_rate_percent: number;
  };
  invalid_records_by_field: Record<string, number>;
  network_summary: {
    unique_source_ips: number;
    unique_destination_ips: number;
    total_bytes: number;
    total_packets: number;
    average_duration_seconds: number;
    protocol_distribution: Record<string, number>;
    top_destination_ports: Record<string, number>;
  };
}
