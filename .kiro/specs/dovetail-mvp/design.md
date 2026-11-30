# Design Document

## Overview

Dovetail is a local, CPU-only machine learning workbench where independently trained classifiers act as interchangeable "organs" wired into a node graph. A Next.js + React Flow Editor authors and observes the graph; a FastAPI backend validates graph revisions, executes them, records inference history, injects failures, routes around failures, transplants replacements, and reconstructs a lost organ from its own recorded outputs.

This design covers the hackathon MVP (DOVETAIL.md Phases 1–4) and implements Requirements 1–20 in `requirements.md`. The demo sequence is **baseline → failure → fallback → transplant → reconstruction**, measured on one fixed test split.

### Design goals and the decisions they drive

| Goal (from requirements) | Decision |
|---|---|
| Reproducible comparisons (R1, R5.6, R19.5) | One versioned `Scenario_Config` fixes dataset, seed, splits, metric, thresholds. All randomness flows from one seed. Splits are derived deterministically. |
| Lossless graph exchange (R3) | A single Pydantic `GraphSpec` model is the one schema; parser and printer are `model_validate` / `model_dump`, giving round-trip equality for free. |
| Reject unsound graphs before running (R4) | A pure `GraphValidator` runs contract, port-type, organ-reference, feature-schema, and acyclicity checks (NetworkX for cycle detection) and returns a deterministic, ordered error list. |
| Degrade instead of stop (R9) | The `Combiner` averages only the probability vectors that actually arrived; the executor records which nodes ran, so a failed organ removes a term rather than aborting the run. |
| Validated, reversible organ swaps (R10–R12) | Transplant and reconstruction always build a *new* `GraphRevision` derived from the degraded revision, validate it, and keep every prior revision for rollback. |
| Recover lost behavior from memory (R13–R14) | `Inference_History` in SQLite stores each organ's inputs and outputs; the reconstruction trainer trains a student only on those records, never on scenario labels. |
| Canvas mirrors the backend (R16) | Every state change emits a `RunEvent` over a WebSocket carrying the active revision id; the Editor re-fetches a revision whenever the event's revision differs from what it shows. |
| Native CPU portability (R20) | `uv` + `pnpm`, loopback bind, single local data directory, scikit-learn CPU estimators only; smoke suite drives the API. |

### Scenario choice (research note)

The MVP uses the **UCI Dry Bean** dataset: 13,611 rows, 16 real-valued morphological features, 7 classes (Seker, Barbunya, Bombay, Cali, Dermason, Horoz, Sira). It is multiclass (so a majority-class baseline is weak and easy to beat), purely tabular (fits logistic regression / random forest / histogram gradient boosting without feature engineering), has no missing values, and is small enough to train three organs within the 120 s budget on 4 CPU cores. It is distributed under CC BY 4.0, so the raw file can be committed into the workspace data directory for offline, network-free loading (R1.2). Source: [UCI Machine Learning Repository — Dry Bean](https://archive.ics.uci.edu/dataset/602/dry+bean+dataset). *Content was rephrased for compliance with licensing restrictions.* Attribution is recorded in the data directory README per CC BY 4.0.

The design does not hard-code the dataset: `Scenario_Config` names the dataset file and the feature/label columns, so any similar tabular CSV can be substituted without code changes.

## Architecture

### Component map

```mermaid
flowchart TB
    subgraph Browser["Editor (Next.js + React Flow)"]
        TB["Top_Bar"]
        LIB["Organ_Library"]
        CANVAS["Canvas"]
        INSP["Inspector"]
        EP["Event_Panel"]
    end

    subgraph API["FastAPI backend (loopback)"]
        REST["HTTP endpoints"]
        WS["Event_Stream (WebSocket)"]
        BUS["Run_Event bus"]
    end

    subgraph Core["Backend core (pure-ish Python)"]
        SCN["Scenario loader + splits"]
        REG["Model_Registry"]
        TRN["Trainer"]
        PARSE["GraphSpec parser/printer"]
        VAL["Graph_Validator"]
        EXEC["Executor (NetworkX order)"]
        HIST["Inference_History (SQLite)"]
        INJ["Failure_Injector"]
        HM["Health_Monitor"]
        CTL["Adaptive_Controller"]
        TS["Transplant_Service"]
        RT["Reconstruction_Trainer"]
        DEMO["Demo_Sequence runner"]
    end

    Browser <-->|HTTP| REST
    WS -->|Run_Events| Browser
    REST --> SCN & REG & TRN & PARSE & VAL & EXEC & INJ & TS & RT & DEMO
    EXEC --> HIST & HM & REG
    HM --> CTL --> EXEC
    TRN --> REG
    TS --> REG & VAL & EXEC
    RT --> REG & HIST & VAL & EXEC
    DEMO --> TRN & EXEC & INJ & TS & RT
    EXEC & TS & RT & INJ & VAL --> BUS --> WS
```

### Layering and dependency rule

The backend follows a clean-architecture dependency direction: the FastAPI layer (routers, WebSocket, DTOs) depends on the core; the core never imports FastAPI. The core is split into:

- **Domain** (`dovetail.domain`): pure dataclasses/Pydantic models and pure functions — `GraphSpec`, `NodeContract`, port types, the `Combiner` averaging rule, the `Adapter` reordering, `GraphValidator`, metric computation, `Gap_Recovery`. No I/O. These hold almost all correctness properties and are the property-testing surface.
- **Services** (`dovetail.services`): orchestration with side effects — `Trainer`, `ModelRegistry`, `Executor`, `InferenceHistory`, `FailureInjector`, `TransplantService`, `ReconstructionTrainer`, `DemoRunner`. These depend on the domain and on adapters (SQLite, filesystem).
- **Adapters/infra** (`dovetail.infra`): SQLite access, artifact filesystem storage, config loading.
- **API** (`dovetail.api`): FastAPI app, routers, WebSocket hub, Pydantic request/response DTOs, mapping to/from domain.

This keeps the pure graph/validation/combiner/adapter logic testable without a server, a database, or a browser (R20 portability, and the testing strategy below).

### Request and run flow (happy path, R5 + R16)

```mermaid
sequenceDiagram
    participant E as Editor
    participant A as API
    participant V as Graph_Validator
    participant X as Executor
    participant H as Inference_History
    participant B as Event bus / WS

    E->>A: POST /graph (GraphSpec JSON)
    A->>V: validate(spec)
    V-->>A: accepted -> new Graph_Revision id
    A-->>E: 201 { revisionId }
    E->>A: POST /graph/{id}/activate
    A-->>E: 200 (Active_Revision set)
    E->>A: POST /runs { split: "test" }
    A->>X: run(active_revision, split)
    A->>B: run_started event
    B-->>E: WS run_started
    loop nodes in topological order
        X->>X: execute node
        X->>H: append records (organ nodes)
        X->>B: node_state event
        B-->>E: WS node_state
    end
    X-->>A: predictions + Vital_Signs + executed node ids
    A->>B: run_completed event
    B-->>E: WS run_completed
```

### State and persistence

All mutable backend state lives under one configurable data directory (R20.6):

```
<data_dir>/
  scenario/            # committed dataset file(s) + scenario_config.json
  artifacts/           # model artifacts: <organ_id>/<version>/model.joblib
  history.sqlite       # Inference_History
  revisions/           # <revision_id>.json  (immutable Graph_Specs)
  registry.sqlite      # organ metadata + availability status
```

Graph revisions are immutable files named by revision id; the registry and history are SQLite. In-memory the API holds only pointers: `Active_Revision` id, `Last_Working_Revision` id, and the set of connected WebSocket clients. Restart re-reads from disk (R7.5), so history and registry survive process restarts.

### Concurrency model

The MVP is single-organism and demo-driven, so runs are serialized: the API holds an `asyncio.Lock` around run execution. Executor CPU work runs in a worker thread (`run_in_threadpool`) so the event loop can keep streaming `RunEvent`s and serving WebSocket traffic. This keeps determinism (one run at a time, R5.6) while meeting the "canvas updates within 1 second" responsiveness target (R16.3).

## Components and Interfaces

Signatures below are the core contracts. Types use Python typing; the domain is framed so each function is directly expressible as a property test.

### Scenario loader (R1)

```python
class ScenarioConfig(BaseModel):
    dataset_id: str
    dataset_file: str                 # relative to <data_dir>/scenario
    feature_columns: list[str]
    label_column: str
    random_seed: int
    split_proportions: dict[str, float]   # keys: train, validation, test, history
    primary_metric: Literal["accuracy", "macro_f1"]
    transplant_threshold: float            # R12
    min_history_records: int               # R13
    recovery_threshold: float              # R14

class Scenario:
    config: ScenarioConfig
    splits: dict[str, pandas.DataFrame]    # disjoint row partitions

def load_scenario(config_path: Path, data_dir: Path) -> Scenario: ...
# Raises ScenarioConfigError(field_name) on missing field or proportions != 1.0 (R1.5)
# Partition is a deterministic seeded shuffle + slice (R1.3, R1.4)
```

Splitting is a single seeded permutation of row indices, then contiguous slices sized by the proportions. Same config + same file ⇒ identical assignments (R1.4). Test rows are tracked by index and excluded from training, candidate evaluation, and student-training history (R1.6) by construction: the executor only writes history for the `History_Split`, and trainers only read train/validation/history partitions.

### Model Registry (R2, R8.2–8.3)

```python
class OrganMetadata(BaseModel):
    organ_id: str
    version: int
    model_family: str                 # "logistic_regression" | "random_forest" |
                                      # "hist_gradient_boosting" | "student" | ...
    feature_schema: list[str]          # ordered feature names (Feature_Schema)
    class_ordering: list[str]          # ordered class labels (Class_Ordering)
    artifact_location: str
    availability: Literal["available", "unavailable"]

class ModelRegistry:
    def register(self, estimator, meta: OrganMetadata) -> OrganMetadata: ...   # assigns version
    def load_estimator(self, organ_id: str, version: int): ...   # raises ArtifactUnavailableError if unavailable (R8.3)
    def get_meta(self, organ_id: str, version: int) -> OrganMetadata: ...
    def list_organs(self) -> list[OrganMetadata]: ...
    def set_availability(self, organ_id: str, version: int, status: str) -> None: ...
    def next_version(self, organ_id: str) -> int: ...   # retains earlier versions (R2.3)
```

Artifacts serialize with `joblib`. The round-trip property (R2.4) holds because the same fitted estimator is dumped then loaded and produces identical `predict_proba`.

### Trainer (R2.1, R11.6, R13 via Reconstruction_Trainer)

```python
class Trainer:
    def train_base_organs(self, scenario: Scenario) -> list[OrganMetadata]: ...
        # logistic_regression, random_forest, hist_gradient_boosting on Training_Split, seeded
    def train_transplant_candidate(self, scenario: Scenario, differ_from: str) -> OrganMetadata: ...
        # a family/config different from the failed organ (R11.6)
```

All estimators are wrapped in a `Pipeline([StandardScaler, estimator])` with fixed `random_state` from the config. Logistic regression needs scaling; trees do not but the uniform pipeline keeps `Feature_Schema` handling identical across organs. Each organ records its `class_ordering` from `estimator.classes_` sorted deterministically.

### Graph domain: spec, parser, printer (R3)

```python
PortType = Literal["TabularFrame", "FeatureMatrix", "ClassProbabilities", "ClassPredictions"]
NodeKind = Literal["Data_Source", "Preprocessor", "Organ_Node", "Combiner", "Output"]

class Port(BaseModel):
    name: str
    port_type: PortType

class NodeContract(BaseModel):
    node_id: str
    kind: NodeKind
    inputs: list[Port]
    outputs: list[Port]
    organ_id: str | None = None       # set for Organ_Node
    organ_version: int | None = None  # set for Organ_Node (R3.5)

class EdgeSpec(BaseModel):
    edge_id: str
    source_node: str
    source_port: str
    target_node: str
    target_port: str

class GraphSpec(BaseModel):
    nodes: list[NodeContract]
    edges: list[EdgeSpec]
    model_config = ConfigDict(extra="forbid")

def parse_graph_spec(doc: dict) -> GraphSpec:   # R3.1; raises GraphSpecError with JSON paths (R3.2)
    ...
def print_graph_spec(spec: GraphSpec) -> dict:  # R3.3
    ...
```

The parser is `GraphSpec.model_validate`; the printer is `model_dump(mode="json")` with sorted keys and a canonical node/edge order. Because printing is canonical, `print(parse(print(x))) == print(x)` for all valid specs (R3.4 round-trip).

### Graph Validator (R4)

```python
@dataclass(frozen=True)
class ValidationError:
    code: str          # "PORT_TYPE_MISMATCH", "CYCLE", "MISSING_ORGAN",
                       # "FEATURE_SCHEMA_MISMATCH", "UNCONNECTED_PORT", "BAD_CONTRACT"
    node_ids: tuple[str, ...]
    edge_id: str | None
    detail: str

@dataclass(frozen=True)
class ValidationResult:
    accepted: bool
    errors: tuple[ValidationError, ...]   # deterministic order

def validate_graph(spec: GraphSpec, registry: ModelRegistry) -> ValidationResult: ...
```

Checks, in fixed order so the error list is deterministic (R4.8 idempotence):
1. Node contract well-formedness (R4 general / `BAD_CONTRACT`).
2. Every required input port has exactly one incoming edge (R4.7 `UNCONNECTED_PORT`).
3. Each edge connects equal port types (R4.3 `PORT_TYPE_MISMATCH`, reports edge id + both types).
4. Each `Organ_Node` references an organ id+version present in the registry (R4.5 `MISSING_ORGAN`).
5. Each `Organ_Node`'s organ `Feature_Schema` equals the upstream `Preprocessor`'s emitted schema (R4.6 `FEATURE_SCHEMA_MISMATCH`, reports mismatched names).
6. Acyclicity via `networkx.is_directed_acyclic_graph`; on failure report a cycle via `networkx.find_cycle` (R4.4 `CYCLE`).

Validation is a pure function of `(spec, registry snapshot)`, so repeating it yields the same result and same errors (R4.8).

### Executor (R5, R6, R7 writes, R9 degradation)

```python
class RunResult(BaseModel):
    run_id: str
    revision_id: str
    split: str
    predictions: list[Prediction]        # one per input row (R5.5)
    vital_signs: VitalSigns
    executed_node_ids: list[str]          # R5.8
    degraded: bool
    failed_node_ids: list[str]

class Executor:
    def run(self, revision: GraphRevision, scenario: Scenario, split: str,
            run_id: str, emit: EventEmitter) -> RunResult: ...
```

Execution order comes from `networkx.topological_sort` over the revision's DAG. The executor binds `revision` at run start and ignores later activation changes for the in-progress run (R5.2, R5.3). For each node it emits `node_state` events (Running → Healthy/Degraded/Failed). The `Combiner` averages the probability vectors of upstream organ nodes that completed, aligned by each organ's `Class_Ordering` to a canonical class index (R5.4). If an organ node is disabled, errored, or references an unavailable artifact, the `Health_Monitor` marks it `Failed` and emits a `Health_Event`; the `Adaptive_Controller` tells the combiner to drop that term (R9.1, R9.2). If at least one upstream organ survives, every row still gets a prediction (R9.4); if none survive, the run ends with a no-surviving-organ error and the `Output` is `Failed` (R9.5).

### Combiner rule (pure domain function — property surface)

```python
def combine(prob_vectors: list[ProbVector], canonical_classes: list[str]) -> ProbVector:
    # Each ProbVector is already aligned to canonical_classes.
    # Returns elementwise mean; argmax gives predicted class. Requires >= 1 vector.
```

### Adapter (R11)

```python
@dataclass(frozen=True)
class Adapter:
    feature_permutation: list[int]   # reindex candidate features -> target Feature_Schema
    class_permutation: list[int]     # reindex candidate prob columns -> target Class_Ordering

    def apply_features(self, X) -> ...: ...
    def apply_classes(self, probs: ProbVector) -> ProbVector: ...

def build_adapter(candidate: OrganMetadata, target: OrganMetadata) -> Adapter:
    # Raises IncompatibleCandidateError(missing_features, mismatched_classes) (R11.3)
    # when feature sets or class sets differ (not just order).
```

The class reordering is a permutation, so applying it then its inverse is the identity (R11.5), and the adapted vector equals the candidate vector reindexed to the target order (R11.4).

### Failure Injector (R8), Health Monitor + Adaptive Controller (R9)

```python
class FailureInjector:
    def disable_node(self, node_id: str) -> None: ...                 # R8.1
    def make_artifact_unavailable(self, organ_id: str, version: int) -> None: ...  # R8.2
```

Disabling sets a per-node flag consulted at execution; making an artifact unavailable moves the artifact file aside and sets registry availability to `unavailable` (R8.2, R8.3). Both emit a `RunEvent` naming the node and organ (R8.4).

### Transplant Service (R11, R12)

```python
class TransplantService:
    def check(self, candidate: OrganMetadata, target_node: str,
              revision: GraphRevision) -> CompatibilityReport: ...     # R11.1–11.3
    def evaluate(self, candidate, adapter, scenario) -> float: ...      # Validation_Split metric (R12.1)
    def transplant(self, candidate, target_node, degraded_revision, scenario
                   ) -> TransplantOutcome: ...
        # On pass: derive new revision referencing candidate, validate, activate (R12.2)
        # On fail: leave Active_Revision, report score vs threshold (R12.3)
```

### Reconstruction Trainer (R13, R14)

```python
class ReconstructionTrainer:
    def reconstruct(self, failed_organ_id: str, failed_version: int,
                    scenario: Scenario) -> ReconstructionOutcome: ...
```

Preconditions: the failed organ's availability must be `unavailable` (R13.2) and it must have at least `min_history_records` records (R13.8). It partitions that organ's `Inference_History` by the config seed into `Student_Training_Partition` and `Archived_Holdout`, disjoint by input row (R13.3, R13.4). If probability vectors were recorded, it distills against them (soft targets); otherwise it trains on recorded predicted classes (R13.5, R13.6). Targets are the organ's recorded outputs only; scenario labels are excluded (R13.7). It then computes `Agreement` and `Majority_Prediction_Agreement` on the holdout (R14.1) and marks the student eligible only if `Agreement` beats the majority baseline (R14.2, R14.3).

Soft-label distillation on scikit-learn (research note): scikit-learn classifiers take hard labels plus per-row `sample_weight`, not probability targets directly. The MVP distills by expanding each history row into one weighted training example per class, with `sample_weight` equal to the recorded probability for that class, and fitting with those sample weights. This is the standard way to pass soft targets to an estimator that accepts sample weights. Sources: [scikit-learn resample / sample weighting](https://scikit-learn.org/stable/modules/generated/sklearn.utils.resample.html) and the soft-label distillation framing in [Rethinking Soft Labels for Knowledge Distillation (ICLR 2021)](https://arxiv.org/abs/2102.00650). *Content was rephrased for compliance with licensing restrictions.* When only predicted classes are recorded, it falls back to ordinary hard-label fitting.

### API surface (R16 + REST)

| Method | Path | Purpose | Requirements |
|---|---|---|---|
| POST | `/scenario/load` | load/validate scenario | R1 |
| POST | `/organs/train-base` | train + register three organs | R2 |
| GET | `/organs` | list organs for library | R2.7, R17 |
| POST | `/graph` | submit GraphSpec, validate, store revision | R3, R4.1–4.8 |
| POST | `/graph/{id}/activate` | set Active_Revision | R4.9 |
| GET | `/graph/{id}` | fetch a revision (for canvas re-sync) | R16.4 |
| POST | `/runs` | run a split on Active_Revision | R5, R6, R7 |
| GET | `/runs/{id}` | run result + Vital_Signs | R6 |
| POST | `/failures/disable-node` | disable organ node | R8.1 |
| POST | `/failures/unavailable-artifact` | remove artifact | R8.2 |
| POST | `/rollback` | activate Last_Working_Revision | R10.2 |
| POST | `/transplant` | check/evaluate/activate candidate | R11, R12 |
| POST | `/reconstruct` | train/evaluate student | R13, R14 |
| POST | `/reconstruct/{id}/activate` | activate eligible student | R14.4 |
| GET | `/comparison` | Run_Comparison table | R15 |
| POST | `/demo/run`, `/demo/reset` | demo sequence | R19 |
| WS | `/events` | Event_Stream of RunEvents | R16 |

### Editor components (R16, R17, R18)

- **Graph store**: Zustand store holding nodes, edges, active revision id, node states, vital signs, run comparison, connection status. React Flow `nodeTypes`/`edgeTypes` are module-level constants (per react-flow skill rules). Node state updates always create new node objects.
- **Custom nodes** per `NodeKind` with labeled, typed `Handle`s (R17.2, R18.3). Connection validation (`isValidConnection`) refuses mismatched port types and surfaces both types (R17.3).
- **WebSocket client**: on each `RunEvent`, if the event's revision id differs from the displayed revision, fetch `/graph/{id}` and replace the canvas graph (R16.4). On disconnect, show a Top_Bar indicator, reconnect, and re-fetch active revision + node states (R16.5).
- **Panels**: Top_Bar (revision id, run controls, vital signs), Organ_Library (drag organs/node types), Inspector (contract, organ meta, failure + transplant controls), Event_Panel (event log + Run_Comparison with Recharts charts and numeric values, R15.4).

## Data Models

### Graph_Spec JSON (the Organism's DNA, R3)

```json
{
  "nodes": [
    {"node_id": "src", "kind": "Data_Source", "inputs": [],
     "outputs": [{"name": "rows", "port_type": "TabularFrame"}]},
    {"node_id": "prep", "kind": "Preprocessor",
     "inputs": [{"name": "rows", "port_type": "TabularFrame"}],
     "outputs": [{"name": "features", "port_type": "FeatureMatrix"}]},
    {"node_id": "lr", "kind": "Organ_Node", "organ_id": "logreg", "organ_version": 1,
     "inputs": [{"name": "features", "port_type": "FeatureMatrix"}],
     "outputs": [{"name": "proba", "port_type": "ClassProbabilities"},
                 {"name": "pred", "port_type": "ClassPredictions"}]},
    {"node_id": "comb", "kind": "Combiner",
     "inputs": [{"name": "in", "port_type": "ClassProbabilities"}],
     "outputs": [{"name": "pred", "port_type": "ClassPredictions"}]},
    {"node_id": "out", "kind": "Output",
     "inputs": [{"name": "pred", "port_type": "ClassPredictions"}], "outputs": []}
  ],
  "edges": [
    {"edge_id": "e1", "source_node": "src", "source_port": "rows",
     "target_node": "prep", "target_port": "rows"}
  ]
}
```

### Inference_History (SQLite, R7)

```sql
CREATE TABLE inference_history (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL,
  revision_id   TEXT NOT NULL,
  node_id       TEXT NOT NULL,
  organ_id      TEXT NOT NULL,
  organ_version INTEGER NOT NULL,
  row_index     INTEGER NOT NULL,          -- input row identity
  input_json    TEXT NOT NULL,             -- feature values as JSON
  predicted_class TEXT NOT NULL,
  proba_json    TEXT,                       -- class probabilities, nullable (R7.2)
  class_ordering_json TEXT                  -- ordering for proba columns
);
CREATE INDEX idx_hist_organ ON inference_history(organ_id, organ_version);
CREATE INDEX idx_hist_run   ON inference_history(run_id);
```

Reading a record reconstructs input values, predicted class, and probabilities equal to what was written (R7.3 storage round-trip), because values are stored as JSON and parsed back with the same numeric types.

### Registry metadata (SQLite)

`organs(organ_id, version, model_family, feature_schema_json, class_ordering_json, artifact_location, availability)`, primary key `(organ_id, version)`.

### Vital_Signs and Run_Comparison (R6, R15)

```python
class VitalSigns(BaseModel):
    primary_metric: float | None     # None when split unlabeled (R6.2)
    mean_confidence: float
    total_latency_ms: float
    per_node_latency_ms: dict[str, float]
    completed_predictions: int
    peak_memory_bytes: int

class RunComparisonRow(BaseModel):
    stage: Literal["baseline", "degraded", "transplanted", "reconstructed"]
    revision_id: str
    primary_metric: float
    total_latency_ms: float
    completed_predictions: int
```

Peak memory is read from `tracemalloc` / `resource.getrusage` for the backend process. `Gap_Recovery = (reconstructed - degraded) / (baseline - degraded)`, reported as undefined when `baseline <= degraded` (R14.6).

### Run_Event (R16.2)

```python
class RunEvent(BaseModel):
    event_type: Literal["run_started","node_state","health","active_revision_changed",
                        "transplant_step","reconstruction_step","run_completed","injection"]
    revision_id: str
    run_id: str | None
    node_ids: list[str]
    timestamp: str          # ISO-8601
    payload: dict
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

These properties target the pure domain layer (splits, serialization, validation, combiner, adapter, metrics) plus a few service invariants that can be exercised with in-memory fakes. UI behavior, environment/portability, and performance budgets are not property tests; they are covered by the Testing Strategy below.

### Property 1: Splits are a disjoint cover

*For any* dataset row count and valid split proportions summing to 1.0, the Training, Validation, Test, and History splits produced by the loader are pairwise disjoint and together contain every dataset row exactly once.

**Validates: Requirements 1.3**

### Property 2: Split assignment is deterministic

*For any* `Scenario_Config` and dataset, partitioning twice produces identical row-index sets for each split.

**Validates: Requirements 1.4**

### Property 3: Invalid scenario config is rejected with the offending field

*For any* config that is missing a required field or whose split proportions do not sum to 1.0, loading raises `ScenarioConfigError` naming that field.

**Validates: Requirements 1.5**

### Property 4: Test split is isolated from training and student history

*For any* run and training sequence, no `Test_Split` row index appears in organ training inputs, candidate evaluation inputs, or the `Inference_History` records used for student training.

**Validates: Requirements 1.6**

### Property 5: Artifact serialization round-trip

*For any* trained organ and any batch of input rows, loading the stored artifact and calling `predict_proba` yields probabilities equal (within floating-point tolerance) to the in-memory organ's probabilities.

**Validates: Requirements 2.4**

### Property 6: Organ training is deterministic

*For any* organ family trained twice with the same `Scenario_Config` and data, the two organs produce identical predictions on the `Test_Split`.

**Validates: Requirements 2.5**

### Property 7: Registry versioning is monotonic and retentive

*For any* sequence of registrations under one organ id, assigned versions are unique and strictly increasing, and every earlier version's metadata remains retrievable.

**Validates: Requirements 2.3**

### Property 8: Graph spec round-trip

*For any* valid `GraphSpec`, printing then parsing then printing produces a JSON document equal to the first printed document.

**Validates: Requirements 3.1, 3.3, 3.4**

### Property 9: Parse errors report JSON paths

*For any* JSON document with injected schema violations, the parser returns an error whose reported locations include the JSON path of each violation.

**Validates: Requirements 3.2**

### Property 10: Port-type-mismatched edges are rejected

*For any* graph containing an edge whose source and target port types differ, the validator rejects the graph and reports that edge id together with both port types.

**Validates: Requirements 4.3**

### Property 11: Cyclic graphs are rejected

*For any* graph containing a directed cycle, the validator rejects the graph and reports node identifiers that lie on the cycle.

**Validates: Requirements 4.4**

### Property 12: Missing organ references are rejected

*For any* graph in which an `Organ_Node` references an organ id or version absent from the registry, the validator rejects the graph and reports that node id and the missing reference.

**Validates: Requirements 4.5**

### Property 13: Feature-schema mismatches are rejected

*For any* graph in which an `Organ_Node`'s organ `Feature_Schema` differs from the upstream `Preprocessor`'s emitted schema, the validator rejects the graph and reports the mismatched feature names.

**Validates: Requirements 4.6**

### Property 14: Unconnected required ports are rejected

*For any* graph in which a required input port has no incoming edge, the validator rejects the graph and reports that node id and port name.

**Validates: Requirements 4.7**

### Property 15: Validation is idempotent

*For any* `GraphSpec`, validating it twice against the same registry snapshot produces the same accept/reject outcome and the same ordered set of errors.

**Validates: Requirements 4.8**

### Property 16: Execution respects topological order

*For any* valid executable graph, every node in the recorded execution order appears after all of its predecessors.

**Validates: Requirements 5.1**

### Property 17: Combiner computes the aligned mean

*For any* non-empty set of class-probability vectors aligned to a canonical class ordering, the combiner output equals the elementwise mean of those vectors and is itself a valid probability distribution (non-negative, sums to 1).

**Validates: Requirements 5.4**

### Property 18: One prediction per input row

*For any* completed run over a split, the executor returns exactly one prediction per input row of that split, covering every row.

**Validates: Requirements 5.5**

### Property 19: Execution is deterministic

*For any* fixed `Graph_Revision`, organ versions, and split, two runs return identical predictions.

**Validates: Requirements 5.6**

### Property 20: Primary metric is well-formed

*For any* predictions and labels over the same classes, the `Primary_Metric` lies in [0, 1] and equals 1.0 exactly when every prediction matches its label.

**Validates: Requirements 6.2**

### Property 21: Majority-class baseline matches the training-majority frequency

*For any* training label distribution and test labels, the `Majority_Class_Baseline` equals the fraction of test rows whose label is the most frequent class in the training labels.

**Validates: Requirements 6.3**

### Property 22: Inference history storage round-trip

*For any* inference-history record (input values, predicted class, and optional probability vector with its class ordering), reading the record back returns values equal (within floating-point tolerance) to those written.

**Validates: Requirements 7.1, 7.2, 7.3**

### Property 23: History record-count invariant

*For any* run over the `History_Split`, the history contains exactly one record per split row for each organ node that completed in the run.

**Validates: Requirements 7.4**

### Property 24: Failure detection sets Failed and emits a Health_Event

*For any* organ node that is disabled, raises an error, or references an unavailable artifact during a run, the health monitor sets that node's state to `Failed` and emits a `Health_Event` naming it.

**Validates: Requirements 8.1, 9.1**

### Property 25: Unavailable artifacts raise on access

*For any* registered organ marked unavailable, the registry reports availability `unavailable` and any request to load its estimator raises `ArtifactUnavailableError`.

**Validates: Requirements 8.2, 8.3**

### Property 26: Fallback uses only surviving organs and still covers every row

*For any* organism run in which a non-empty strict subset of upstream organ nodes fails while at least one survives, the combiner averages exactly the surviving organs' probability vectors and the run returns a prediction for every input row.

**Validates: Requirements 9.2, 9.4**

### Property 27: All organs failing ends the run with a no-surviving-organ error

*For any* organism run in which every upstream organ node of the combiner fails, the run ends with a no-surviving-organ error and the `Output` node state is `Failed`.

**Validates: Requirements 9.5**

### Property 28: Last working revision tracks only clean runs

*For any* sequence of runs, the `Last_Working_Revision` equals the revision of the most recent run that produced a prediction for every row with no node in the `Failed` state, and is never set from a degraded or failed run.

**Validates: Requirements 10.1**

### Property 29: All accepted revisions are retained

*For any* sequence of accepted graph revisions, each one remains retrievable by its revision id.

**Validates: Requirements 10.3**

### Property 30: Adapter aligns candidate probabilities to the target ordering

*For any* candidate probability vector and any class permutation relating the candidate's `Class_Ordering` to the target's, the adapter output equals the candidate vector reindexed to the target `Class_Ordering`.

**Validates: Requirements 11.2, 11.4**

### Property 31: Adapter class reordering round-trip

*For any* adapter class permutation, applying the reordering and then its inverse returns the original probability vector.

**Validates: Requirements 11.5**

### Property 32: Incompatible candidates are rejected

*For any* candidate whose `Feature_Schema` lacks a feature required by the target, or whose `Class_Ordering` is a different set of classes (not merely a reordering), the transplant service rejects it and reports each missing feature or mismatched class.

**Validates: Requirements 11.3**

### Property 33: Transplant activation follows the threshold

*For any* candidate validation score, the transplant service activates a new derived-and-validated revision when the score meets the acceptance threshold, and otherwise leaves the `Active_Revision` unchanged while reporting the measured score and the threshold.

**Validates: Requirements 12.2, 12.3**

### Property 34: Reconstruction trains only on the failed organ's own history

*For any* multi-organ inference history, reconstructing one organ uses training rows that all belong to that organ's id and version.

**Validates: Requirements 13.1**

### Property 35: Reconstruction requires an unavailable artifact

*For any* organ whose availability is `available`, reconstruction refuses to start and reports that the artifact must be made unavailable first.

**Validates: Requirements 13.2**

### Property 36: Reconstruction requires enough records

*For any* history record count, reconstruction refuses when the count is below the configured minimum and proceeds otherwise, reporting the available and required counts on refusal.

**Validates: Requirements 13.8**

### Property 37: Student training/holdout partition is disjoint and deterministic

*For any* failed organ's history, the `Student_Training_Partition` and `Archived_Holdout` share no input row and are reproduced identically under the same seed.

**Validates: Requirements 13.3, 13.4**

### Property 38: Student training excludes scenario labels

*For any* reconstruction, the student's training targets are the failed organ's recorded outputs and no scenario label feeds the student training.

**Validates: Requirements 13.7**

### Property 39: Agreement metrics are well-formed

*For any* student and recorded predictions on the holdout, the `Agreement` and `Majority_Prediction_Agreement` lie in [0, 1], and the majority agreement equals the fraction of holdout rows matching the training-partition majority predicted class.

**Validates: Requirements 14.1**

### Property 40: Student eligibility follows agreement comparison

*For any* pair of agreement values, the student is eligible exactly when its `Agreement` strictly exceeds the `Majority_Prediction_Agreement`, and is otherwise rejected with both values reported.

**Validates: Requirements 14.2, 14.3**

### Property 41: Gap recovery formula with undefined guard

*For any* baseline, degraded, and reconstructed `Primary_Metric` scores, `Gap_Recovery` equals (reconstructed − degraded) / (baseline − degraded) when baseline > degraded, and is reported as undefined when baseline ≤ degraded.

**Validates: Requirements 14.5, 14.6**

### Property 42: Run comparison uses identical test rows

*For any* set of baseline, degraded, transplanted, and reconstructed runs feeding the comparison, every stage's evaluated row-index set equals the `Test_Split` index set.

**Validates: Requirements 15.1**

### Property 43: Every Run_Event carries its required fields

*For any* backend transition that emits a `RunEvent`, the event includes a revision id, an event type, a timestamp, and the affected node ids, and includes a run id whenever a run is in progress.

**Validates: Requirements 16.1, 16.2**

## Error Handling

The backend distinguishes **validation/precondition errors** (the caller gave something unacceptable; respond and continue) from **run faults** (an organ failed mid-run; degrade and continue) from **internal errors** (a bug; fail the request).

### Error taxonomy

| Error | Raised by | Surface | Requirement |
|---|---|---|---|
| `ScenarioConfigError(field)` | scenario loader | 422 with field name | R1.5 |
| `GraphSpecError(violations[])` | parser | 422 with JSON paths | R3.2 |
| `GraphValidationError(errors[])` | validator (via API) | 422 with ordered `ValidationError` list; Canvas highlights node/edge ids | R4.3–4.7, R17.5 |
| `ArtifactUnavailableError` | registry | surfaced as a node `Failed` + `Health_Event` during a run (not a 500) | R8.3, R9.1 |
| `NoSurvivingOrganError` | executor | run ends, `Output` `Failed`, `run_completed` event with error payload | R9.5 |
| `IncompatibleCandidateError(missing, mismatched)` | transplant service | 422 listing missing features / mismatched classes | R11.3 |
| `ReconstructionPreconditionError(reason, counts?)` | reconstruction trainer | 422 (`must be unavailable` / available vs required counts) | R13.2, R13.8 |
| `DemoCheckFailure(step, measured, threshold)` | demo runner | sequence stops; `Event_Panel` reports the failed check | R19.3 |

### Degradation vs failure

Organ faults never crash a run. The executor wraps each organ node: disabled flag, raised exception, or `ArtifactUnavailableError` all convert to a `Failed` node state plus a `Health_Event`, and the adaptive controller drops that term from the combiner (R9). Only when **no** organ survives does the run itself fault (R9.5). This is the central resilience behavior and is covered by Properties 24, 26, and 27.

### Reversibility and safety

- Transplant and reconstruction never mutate the running revision in place; they build a new revision, validate it, and activate only on success, so a bad candidate cannot corrupt the active graph (R12.2, R14.4).
- `make_artifact_unavailable` moves the artifact aside rather than deleting it, so `Demo_Sequence` reset can restore base organs and artifacts (R19.4).
- Every accepted revision is retained on disk; rollback re-points `Active_Revision` to the `Last_Working_Revision` (R10).

### Editor-side errors

- Connection attempts between mismatched ports are refused in the UI before submission, showing both port types (R17.3); this mirrors validator Property 10 at the interaction layer.
- Validation errors returned from `/graph` are mapped to Canvas highlights on the referenced node/edge ids (R17.4, R17.5).
- A dropped `Event_Stream` shows a disconnected indicator, auto-reconnects, and re-fetches the active revision and node states so the Canvas cannot silently drift from the backend (R16.5).

## Testing Strategy

The MVP uses a dual approach: **property-based tests** for the pure domain logic and service invariants above, and **example / integration / smoke tests** for UI, wiring, performance, and environment concerns that are not universally quantifiable.

### Property-based testing

- **Library**: [Hypothesis](https://hypothesis.readthedocs.io/) for the Python backend (all 43 properties live here, since the domain logic is Python). The TypeScript Editor has no property-level logic in the MVP, so [fast-check](https://fast-check.dev/) is only introduced if client-side pure logic appears; none is currently planned.
- **No hand-rolled PBT**: use Hypothesis strategies; do not implement generators/shrinking from scratch.
- **Iterations**: configure each property test for at least 100 examples (`@settings(max_examples=100)` or higher), relying on Hypothesis randomization and shrinking.
- **Tagging**: each property test carries a comment in the form
  `# Feature: dovetail-mvp, Property {number}: {property_text}`
  and references the design property it implements. Each correctness property is implemented by a **single** property-based test.
- **Custom strategies** (in a shared `tests/strategies.py`):
  - `graph_specs()` — valid executable graphs (Data_Source → Preprocessor → N Organ_Nodes → Combiner → Output), plus mutators that inject one defect (type-mismatched edge, back edge for a cycle, missing organ ref, schema mismatch, dropped required edge) for the rejection properties (10–14).
  - `prob_vectors(n_classes)` — normalized probability vectors; `class_permutations()` for adapter properties (30, 31).
  - `split_proportions()` — non-negative weights normalized to sum 1.0, and a "broken" variant that does not sum to 1.0 for Property 3.
  - `history_records()` — organ outputs with/without probability vectors for Properties 22, 23, 34, 37, 38.
  - Fakes: an in-memory `FakeRegistry` and in-memory SQLite (`:memory:`) so validation, combiner, adapter, and history properties run without disk or network, keeping 100+ iterations cheap (per the decision guide, these are YOUR-code pure/low-cost cases).

### Example and edge-case unit tests

Concrete scenarios that are not universal: accepted-spec storage returns an id (R4.2), executed-node-id set equals reached nodes (R5.8), baseline-beats-majority report (R6.4), probability-present vs classes-only distillation branches (R13.5/13.6), student metadata recording (R13.9), transplant activation state transitions Recovering→Healthy (R12.4), degraded/transplanted metric-difference reports (R9.6, R12.5), gap-recovery-meets-threshold report (R14.7), injection event content (R8.4), and the Gap_Recovery baseline≤degraded edge (R14.6, also guarded inside Property 41).

### Integration tests (API, through FastAPI `TestClient`)

History durability across a reopened connection (R7.5), end-to-end run producing predictions and vital signs, the full transplant path, the full reconstruction path, the `Demo_Sequence` order and panel reporting (R19.1–19.3), reset-then-rerun restoration (R19.4), and demo reproducibility — running the sequence twice from reset and asserting identical per-step `Primary_Metric` (R19.5, verified at integration scale rather than 100 iterations because each run is expensive).

### Performance budgets (timed integration tests)

Three-organ base training within 120 s (R2.6), a Test_Split run within 10 s (R5.7), and student training within 120 s (R13.10), all on a 4-core CPU using the real scenario dataset. These assert wall-clock budgets, so they are single timed runs, not property tests.

### Frontend tests

- **Component tests** (Vitest + React Testing Library): typed port labels and connection refusal (R17.2, R17.3), Inspector contract/organ content (R17.6, R12.6), Top_Bar vital-signs presence (R6.5), Event_Panel comparison rows and the Recharts chart + numeric values (R15.2–15.4, R16.6), and node state rendered as text label + icon + color (R18.3, R18.4).
- **Accessibility checks**: body-text contrast ratio ≥ 4.5:1 on the dark graphite theme (R18.6) and non-color state indicators (R18.3–18.5), via automated contrast assertions.
- **End-to-end** (Playwright, per the react-flow e2e guidance): drag-to-add node (R17.1), submit-and-highlight validation errors (R17.4, R17.5), canvas update within 1 s of an event (R16.3), revision re-sync when an event's revision differs (R16.4), and disconnect/reconnect resilience (R16.5).

### Smoke / portability suite

The `Smoke_Test_Suite` drives training, failure injection, fallback, transplant, and reconstruction through the API on CPU (R20.4), asserts loopback binding by default (R20.3), presence of committed `uv` and `pnpm` lockfiles (R20.2), and that all writes are rooted under the configured data directory (R20.6). It runs natively with documented commands on Windows x86-64, macOS (Apple Silicon and Intel), and Linux (x86-64 and ARM64) (R20.1, R20.5).

### Coverage map (requirement → test kind)

| Requirement area | Property | Example/Component | Integration | Smoke |
|---|---|---|---|---|
| R1 Scenario | 1,2,3,4 | — | — | — |
| R2 Organs | 5,6,7 | R2.7 | R2.6 | — |
| R3 Serialization | 8,9 | — | — | — |
| R4 Validation | 10–15 | R4.2 | — | — |
| R5 Execution | 16,18,19 | R5.8 | — | R5.7 |
| R6 Vital signs | 20,21 | R6.4,R6.5 | — | — |
| R7 History | 22,23 | — | R7.5 | — |
| R8 Injection | 24,25 | R8.4,R8.5 | — | — |
| R9 Fallback | 24,26,27 | R9.3,R9.6 | — | — |
| R10 Rollback | 28,29 | R10.2 | — | — |
| R11 Transplant compat | 30,31,32 | R11.6 | — | — |
| R12 Transplant activation | 33 | R12.4,R12.5,R12.6 | R12 path | — |
| R13 Reconstruction | 34,35,36,37,38 | R13.5,R13.6,R13.9 | R13.10 | — |
| R14 Reconstruction eval | 39,40,41 | R14.4,R14.7 | — | — |
| R15 Comparison | 42 | R15.2–15.4 | — | — |
| R16 Events | 43 | R16.4,R16.6 | — | R16.3,R16.5 (e2e) |
| R17 Authoring | — | R17.* | — | — |
| R18 Layout/status | — | R18.* | — | — |
| R19 Demo | — | R19.3 | R19.1,19.2,19.4,19.5 | — |
| R20 Portability | — | — | R20.4 | R20.1–20.6 |
