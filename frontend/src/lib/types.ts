// Mirrors of the backend Pydantic models (snake_case on purpose).

export type PortType =
  | "TabularFrame"
  | "FeatureMatrix"
  | "ClassProbabilities"
  | "ClassPredictions";

export type NodeKind =
  | "Data_Source"
  | "Preprocessor"
  | "Organ_Node"
  | "Combiner"
  | "Output";

export type NodeState =
  | "Idle"
  | "Running"
  | "Healthy"
  | "Degraded"
  | "Failed"
  | "Recovering";

export interface Port {
  name: string;
  port_type: PortType;
}

export interface NodeContract {
  node_id: string;
  kind: NodeKind;
  inputs: Port[];
  outputs: Port[];
  organ_id?: string | null;
  organ_version?: number | null;
}

export interface EdgeSpec {
  edge_id: string;
  source_node: string;
  source_port: string;
  target_node: string;
  target_port: string;
}

export interface GraphSpec {
  nodes: NodeContract[];
  edges: EdgeSpec[];
}

export interface GraphRevision {
  revision_id: string;
  spec: GraphSpec;
}

export interface OrganMetadata {
  organ_id: string;
  version: number;
  model_family: string;
  feature_schema: string[];
  class_ordering: string[];
  artifact_location: string;
  availability: "available" | "unavailable";
}

export type EventType =
  | "run_started"
  | "node_state"
  | "health"
  | "active_revision_changed"
  | "transplant_step"
  | "reconstruction_step"
  | "run_completed"
  | "injection";

export interface RunEvent {
  event_type: EventType;
  revision_id: string;
  run_id: string | null;
  node_ids: string[];
  timestamp: string;
  payload: Record<string, unknown>;
}

export interface Prediction {
  row_index: number;
  predicted_class: string;
  confidence?: number | null;
}

export interface VitalSigns {
  primary_metric: number | null;
  mean_confidence: number;
  total_latency_ms: number;
  per_node_latency_ms: Record<string, number>;
  completed_predictions: number;
  peak_memory_bytes: number;
}

export type Split = "train" | "validation" | "test" | "history";

export interface RunResult {
  run_id: string;
  revision_id: string;
  split: string;
  predictions: Prediction[];
  vital_signs: VitalSigns;
  executed_node_ids: string[];
  degraded: boolean;
  failed_node_ids: string[];
}

export interface RunComparisonRow {
  stage: string;
  revision_id: string;
  primary_metric: number | null;
  total_latency_ms: number;
  completed_predictions: number;
}

export interface Comparison {
  rows: RunComparisonRow[];
  majority_class_baseline: number;
  beats_majority: boolean | null;
}

/** Graph validation error (POST /graph 422, semantic validation). */
export interface ValidationError {
  code: string;
  node_ids: string[];
  edge_id: string | null;
  detail: string;
}

/** Schema violation (POST /graph 422, malformed Graph_Spec). */
export interface SchemaViolation {
  path: string;
  message: string;
}

export interface ScenarioConfig {
  dataset_id: string;
  dataset_file: string;
  feature_columns: string[];
  label_column: string;
  random_seed: number;
  split_proportions: Record<string, number>;
  primary_metric: "accuracy" | "macro_f1";
  transplant_threshold: number;
  min_history_records: number;
  recovery_threshold: number;
}

export interface ScenarioLoaded {
  config: ScenarioConfig;
  split_sizes: Record<string, number>;
}

export type SubmitGraphResult =
  | { ok: true; revision_id: string }
  | { ok: false; errors: (ValidationError | SchemaViolation)[] };
