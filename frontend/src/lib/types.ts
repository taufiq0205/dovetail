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
  | "injection"
  | "demo_step"
  | "demo_check_failed";

export type DemoStepName = "baseline" | "failure" | "fallback" | "transplant" | "reconstruction";

export interface DemoStepResult {
  step: DemoStepName;
  revision_id: string;
  primary_metric: number | null;
}

/** HTTP 409 body of POST /demo/run: the step whose check failed. */
export interface DemoCheckFailure {
  detail: string;
  step: DemoStepName;
  measured: number;
  threshold: number;
}

export type DemoRunResult =
  | { ok: true; steps: DemoStepResult[] }
  | { ok: false; failure: DemoCheckFailure };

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
  /** Reconstruction fields; null until a student is reconstructed / the three runs exist. */
  agreement?: number | null;
  majority_prediction_agreement?: number | null;
  gap_recovery?: number | null;
  /** True when baseline and degraded scores are equal, so there is no gap to recover. */
  gap_recovery_undefined?: boolean;
  gap_recovery_note?: string | null;
  meets_recovery_threshold?: boolean | null;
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

export type TransplantMode = "check" | "evaluate" | "activate";

/** POST /transplant mode=check (adapter omitted by the backend). */
export interface CompatibilityReport {
  compatible: boolean;
  missing_features: string[];
  mismatched_classes: string[];
  port_types_match: boolean;
  feature_order_differs: boolean;
  class_order_differs: boolean;
}

/** POST /transplant mode=evaluate. */
export interface EvaluationReport extends CompatibilityReport {
  score: number;
  threshold: number;
  passed: boolean;
}

/** POST /transplant mode=activate. */
export interface TransplantOutcome {
  activated: boolean;
  score: number;
  threshold: number;
  revision_id: string | null;
  organ_id: string | null;
  organ_version: number | null;
  validation_errors: string[];
}

export interface TransplantResultByMode {
  check: CompatibilityReport;
  evaluate: EvaluationReport;
  activate: TransplantOutcome;
}

/** 422 detail from POST /transplant. */
export interface IncompatibleDetail {
  detail: string;
  missing_features: string[];
  mismatched_classes: string[];
}

export interface TransplantRequest {
  organ_id: string;
  version: number;
  node_id: string;
}

export type TransplantResult<M extends TransplantMode> =
  | { ok: true; result: TransplantResultByMode[M] }
  | { ok: false; incompatible: IncompatibleDetail };

/** POST /reconstruct 201. */
export interface ReconstructionOutcome {
  reconstruction_id: string;
  eligible: boolean;
  agreement: number;
  majority_agreement: number;
  organ_id: string;
  organ_version: number;
  train_records: number;
  holdout_records: number;
  distillation: "soft" | "hard";
}
/** POST /reconstruct 422: not enough history records. */
export interface HistoryShortfall {
  detail: string;
  available: number;
  required: number;
}
export type ReconstructResult =
  | { ok: true; outcome: ReconstructionOutcome }
  | { ok: false; shortfall: HistoryShortfall };
/** POST /reconstruct/{id}/activate 200. */
export interface ReconstructionActivation {
  activated: boolean;
  revision_id: string;
  organ_id: string;
  organ_version: number;
}
