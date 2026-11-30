# Implementation Plan: Dovetail MVP

## Overview

The plan builds Dovetail bottom-up so the demo sequence becomes runnable one stage at a time: baseline (tasks 1–10), failure and fallback (11–12), transplant (13–14), reconstruction (15–16), then the scripted demo and smoke suite (17–18).

The backend is Python 3.12 managed with `uv` under `backend/`, with the package at `backend/src/dovetail/` split into `domain` (pure logic), `services` (orchestration), `infra` (SQLite, filesystem, config), and `api` (FastAPI). The core never imports FastAPI. The frontend is a `pnpm`-managed Next.js + TypeScript app under `frontend/` using `@xyflow/react`, Tailwind CSS, shadcn/ui, Zustand, and Recharts. The default data directory is `data/` at the workspace root. The scenario dataset is committed there, and runtime state (artifacts, SQLite files, revisions) is written under the same directory and git-ignored.

Property tests use Hypothesis with `@settings(max_examples=100)` or higher. Each lives in its own file `backend/tests/property/test_pNN_<slug>.py` and starts with the comment `# Feature: dovetail-mvp, Property NN: <property text>`.

Before starting a task, load each skill listed in its `_Skills:_` line from `.kiro/skills/<skill>/SKILL.md`.

## Tasks

- [ ] 1. Scaffold the project and commit the scenario
  - [ ] 1.1 Scaffold the uv-managed FastAPI backend
    - Create `backend/pyproject.toml` (project `dovetail`, src layout) with runtime deps: fastapi, uvicorn, pydantic v2, pandas, numpy, scikit-learn, networkx, joblib; dev deps: pytest, hypothesis, httpx; run `uv lock` and commit `backend/uv.lock`
    - Create `backend/src/dovetail/{domain,services,infra,api}/__init__.py` and `backend/src/dovetail/settings.py` with a `Settings` model: `data_dir` (default `<workspace>/data`, overridable by `DOVETAIL_DATA_DIR`), `host` default `127.0.0.1`, `port`
    - Add a `dovetail-api` entry point that starts uvicorn bound to `settings.host`
    - Create `backend/tests/conftest.py` with a `tmp_data_dir` fixture that copies `data/scenario/` into a temporary data directory
    - _Requirements: 20.2, 20.3, 20.6_
    - _Skills: python-uv, fastapi-python, clean-architecture_

  - [ ] 1.2 Scaffold the pnpm-managed Next.js frontend
    - Create `frontend/` with Next.js (App Router, TypeScript, `src/` dir), Tailwind CSS, shadcn/ui (`components.json`, base components: button, badge, card, separator, scroll-area, tooltip), `@xyflow/react`, `zustand`, `recharts`, `lucide-react`; commit `frontend/pnpm-lock.yaml`
    - Add Vitest + React Testing Library + jsdom config (`vitest.config.ts`, `pnpm test` runs `vitest --run`) and Playwright config (`playwright.config.ts`, `pnpm e2e`)
    - Add `NEXT_PUBLIC_API_URL` (default `http://127.0.0.1:8000`) in `frontend/src/lib/config.ts`
    - _Requirements: 20.2_
    - _Skills: pnpm, shadcn, tailwind-design-system_

  - [ ] 1.3 Commit the Dry Bean dataset and the Scenario_Config
    - Add `backend/scripts/fetch_dry_bean.py`, a one-off developer script that downloads the UCI Dry Bean archive and converts the spreadsheet to `data/scenario/dry_bean.csv`; run it once and commit the CSV (runtime code never touches the network)
    - Write `data/scenario/scenario_config.json`: `dataset_id`, `dataset_file`, the 16 feature column names exactly as they appear in the CSV, `label_column`, `random_seed`, `split_proportions` (train/validation/test/history summing to 1.0), `primary_metric`, `transplant_threshold`, `min_history_records`, `recovery_threshold`
    - Write `data/scenario/README.md` with the CC BY 4.0 attribution and source URL
    - Add `.gitignore` entries for `data/artifacts/`, `data/revisions/`, `data/*.sqlite`, `data/quarantine/`, `.venv/`, `node_modules/`, `.next/`
    - _Requirements: 1.1, 1.2, 20.6_
    - _Skills: python, pandas-performance_

- [ ] 2. Implement the scenario loader and deterministic splits
  - [ ] 2.1 Implement `ScenarioConfig`, `Scenario`, and `load_scenario`
    - In `backend/src/dovetail/domain/scenario.py`: `ScenarioConfig` Pydantic model with every field from the design, `ScenarioConfigError(field_name)`, and a pure `partition_rows(n_rows, proportions, seed) -> dict[str, np.ndarray]` that does one seeded permutation and contiguous slices
    - In `backend/src/dovetail/infra/scenario_loader.py`: `load_scenario(config_path, data_dir)` reads the local CSV, validates required fields and that proportions sum to 1.0 (tolerance 1e-9), and returns `Scenario` with split DataFrames that keep the original row index
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_
    - _Skills: pandas-performance, numpy, clean-architecture_

  - [ ]* 2.2 Write property test for split disjointness and coverage
    - **Property 1: Splits are a disjoint cover**
    - **Validates: Requirements 1.3**
    - _Skills: python-testing, numpy_

  - [ ]* 2.3 Write property test for split determinism
    - **Property 2: Split assignment is deterministic**
    - **Validates: Requirements 1.4**
    - _Skills: python-testing, numpy_

  - [ ]* 2.4 Write property test for invalid scenario configs
    - **Property 3: Invalid scenario config is rejected with the offending field**
    - Generate configs with one required field removed, and proportions perturbed so they do not sum to 1.0
    - **Validates: Requirements 1.5**
    - _Skills: python-testing_

- [ ] 3. Implement the Model_Registry and base organ training
  - [ ] 3.1 Implement artifact storage and the Model_Registry
    - In `backend/src/dovetail/domain/organs.py`: `OrganMetadata` and `ArtifactUnavailableError`
    - In `backend/src/dovetail/infra/registry_store.py`: SQLite table `organs` keyed by `(organ_id, version)` per the design, stored at `<data_dir>/registry.sqlite`; joblib artifacts at `<data_dir>/artifacts/<organ_id>/<version>/model.joblib`
    - In `backend/src/dovetail/services/registry.py`: `ModelRegistry` with `register`, `next_version`, `get_meta`, `list_organs`, `load_estimator` (raises `ArtifactUnavailableError` when availability is `unavailable` or the file is missing), `set_availability`, and a `snapshot()` read-only view for the validator
    - _Requirements: 2.2, 2.3, 8.3_
    - _Skills: clean-architecture, python, scikit-learn_

  - [ ]* 3.2 Write property test for registry versioning
    - **Property 7: Registry versioning is monotonic and retentive**
    - **Validates: Requirements 2.3**
    - _Skills: python-testing_

  - [ ]* 3.3 Write property test for unavailable artifacts
    - **Property 25: Unavailable artifacts raise on access**
    - Use a temporary SQLite file and small dummy estimators
    - **Validates: Requirements 8.2, 8.3**
    - _Skills: python-testing_

  - [ ] 3.4 Implement the Trainer for the three base organs
    - In `backend/src/dovetail/services/trainer.py`: `Trainer.train_base_organs(scenario)` fits `Pipeline([StandardScaler, est])` for `LogisticRegression`, `RandomForestClassifier`, and `HistGradientBoostingClassifier` on the Training_Split only, with `random_state` from the config and `n_jobs` capped at 4
    - Record `feature_schema` from the config feature columns and `class_ordering` from `estimator.classes_`, then register each organ (ids `logreg`, `randforest`, `histgb`)
    - _Requirements: 1.6, 2.1, 2.2, 2.5_
    - _Skills: scikit-learn, pandas-performance_

  - [ ]* 3.5 Write property test for artifact round-trip
    - **Property 5: Artifact serialization round-trip**
    - Train on small generated datasets to keep 100 examples fast; compare `predict_proba` with `numpy.allclose`
    - **Validates: Requirements 2.4**
    - _Skills: python-testing, scikit-learn, numpy_

  - [ ]* 3.6 Write property test for training determinism
    - **Property 6: Organ training is deterministic**
    - Use small generated datasets and seeds; assert identical predictions for each family
    - **Validates: Requirements 2.5**
    - _Skills: python-testing, scikit-learn, numpy_

  - [ ]* 3.7 Write timed integration test for base training
    - Train the three base organs on the real Dry Bean Training_Split and assert completion within 120 seconds
    - _Requirements: 2.6_
    - _Skills: python-testing, scikit-learn_

- [ ] 4. Implement the Graph_Spec model, parser, and printer
  - [ ] 4.1 Implement `GraphSpec`, `parse_graph_spec`, and `print_graph_spec`
    - In `backend/src/dovetail/domain/graph.py`: `PortType`, `NodeKind`, `Port`, `NodeContract` (with `organ_id`/`organ_version`), `EdgeSpec`, `GraphSpec` (`extra="forbid"`)
    - `parse_graph_spec(doc)` wraps `model_validate` and raises `GraphSpecError` whose violations carry JSON paths built from Pydantic error `loc` tuples (for example `$.nodes[2].kind`)
    - `print_graph_spec(spec)` emits canonical JSON: nodes sorted by `node_id`, edges by `edge_id`, sorted keys
    - _Requirements: 3.1, 3.2, 3.3, 3.5_
    - _Skills: python, clean-architecture_

  - [ ]* 4.2 Write property test for Graph_Spec round-trip
    - **Property 8: Graph spec round-trip**
    - **Validates: Requirements 3.1, 3.3, 3.4**
    - _Skills: python-testing_

  - [ ]* 4.3 Write property test for parse-error JSON paths
    - **Property 9: Parse errors report JSON paths**
    - Inject violations (wrong type, unknown key, invalid enum value) at generated paths and assert each path is reported
    - **Validates: Requirements 3.2**
    - _Skills: python-testing_

- [ ] 5. Implement the Graph_Validator
  - [ ] 5.1 Implement `validate_graph`
    - In `backend/src/dovetail/domain/validation.py`: `ValidationError`, `ValidationResult`, and a `RegistrySnapshot` protocol (lookup by organ id + version returning `feature_schema` and `class_ordering`)
    - Run checks in the fixed design order: `BAD_CONTRACT`, `UNCONNECTED_PORT`, `PORT_TYPE_MISMATCH`, `MISSING_ORGAN`, `FEATURE_SCHEMA_MISMATCH`, `CYCLE` (`networkx.is_directed_acyclic_graph` and `networkx.find_cycle`); sort errors deterministically within each check
    - The Preprocessor's emitted Feature_Schema is the Scenario feature column list, passed in as an argument
    - _Requirements: 4.1, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8_
    - _Skills: networkx, clean-architecture_

  - [ ]* 5.2 Write shared graph strategies and fakes
    - In `backend/tests/strategies.py`: `graph_specs()` generating valid Data_Source → Preprocessor → N Organ_Nodes → Combiner → Output graphs, and one mutator per defect (type-mismatched edge, back edge, missing organ ref, schema mismatch, dropped required edge)
    - In `backend/tests/fakes.py`: `FakeRegistry` implementing `RegistrySnapshot` in memory
    - Required by tasks 5.3–5.8 and 6.10–6.12
    - _Requirements: 4.3, 4.4, 4.5, 4.6, 4.7_
    - _Skills: python-testing, networkx_

  - [ ]* 5.3 Write property test for port-type mismatches
    - **Property 10: Port-type-mismatched edges are rejected**
    - **Validates: Requirements 4.3**
    - _Skills: python-testing_

  - [ ]* 5.4 Write property test for cycles
    - **Property 11: Cyclic graphs are rejected**
    - **Validates: Requirements 4.4**
    - _Skills: python-testing, networkx_

  - [ ]* 5.5 Write property test for missing organ references
    - **Property 12: Missing organ references are rejected**
    - **Validates: Requirements 4.5**
    - _Skills: python-testing_

  - [ ]* 5.6 Write property test for feature-schema mismatches
    - **Property 13: Feature-schema mismatches are rejected**
    - **Validates: Requirements 4.6**
    - _Skills: python-testing_

  - [ ]* 5.7 Write property test for unconnected required ports
    - **Property 14: Unconnected required ports are rejected**
    - **Validates: Requirements 4.7**
    - _Skills: python-testing_

  - [ ]* 5.8 Write property test for validation idempotence
    - **Property 15: Validation is idempotent**
    - Generate both valid and mutated graphs
    - **Validates: Requirements 4.8**
    - _Skills: python-testing_

- [ ] 6. Implement the combiner, metrics, inference history, and executor
  - [ ] 6.1 Implement the Combiner rule
    - In `backend/src/dovetail/domain/combiner.py`: `align_to_canonical(probs, class_ordering, canonical_classes)` and `combine(prob_vectors, canonical_classes)` returning the elementwise mean and argmax class; raise on an empty input
    - _Requirements: 5.4_
    - _Skills: numpy_

  - [ ]* 6.2 Write property test for the combiner mean
    - **Property 17: Combiner computes the aligned mean**
    - **Validates: Requirements 5.4**
    - _Skills: python-testing, numpy_

  - [ ] 6.3 Implement metric functions
    - In `backend/src/dovetail/domain/metrics.py`: `primary_metric(y_true, y_pred, kind)` for `accuracy` and `macro_f1`, `majority_class_baseline(train_labels, test_labels, kind)`, `mean_confidence(probs)`
    - _Requirements: 6.2, 6.3_
    - _Skills: scikit-learn, numpy_

  - [ ]* 6.4 Write property test for the primary metric
    - **Property 20: Primary metric is well-formed**
    - **Validates: Requirements 6.2**
    - _Skills: python-testing, scikit-learn_

  - [ ]* 6.5 Write property test for the majority-class baseline
    - **Property 21: Majority-class baseline matches the training-majority frequency**
    - **Validates: Requirements 6.3**
    - _Skills: python-testing, scikit-learn_

  - [ ] 6.6 Implement the Inference_History store
    - In `backend/src/dovetail/infra/history_store.py`: create the `inference_history` table and both indexes from the design at `<data_dir>/history.sqlite`; `append_many(records)` in one transaction; `read_for_organ(organ_id, version)`; `read_for_run(run_id)`
    - In `backend/src/dovetail/domain/history.py`: `HistoryRecord` dataclass (row_index, inputs, predicted_class, optional proba and class_ordering, ids); JSON encode/decode that preserves float values
    - _Requirements: 7.1, 7.2, 7.3, 7.5_
    - _Skills: python, clean-architecture_

  - [ ]* 6.7 Write property test for history storage round-trip
    - **Property 22: Inference history storage round-trip**
    - Use `:memory:` SQLite; generate records with and without probability vectors
    - **Validates: Requirements 7.1, 7.2, 7.3**
    - _Skills: python-testing_

  - [ ]* 6.8 Write integration test for history durability
    - Write records, close the connection, reopen the same SQLite file, and assert the records are unchanged
    - _Requirements: 7.5_
    - _Skills: python-testing_

  - [ ] 6.9 Implement the Executor for healthy runs
    - In `backend/src/dovetail/domain/run.py`: `Prediction`, `VitalSigns`, `RunResult`, `GraphRevision` (revision id + `GraphSpec`), and an `EventEmitter` protocol
    - In `backend/src/dovetail/services/executor.py`: `Executor.run(revision, scenario, split, run_id, emit)` binds the passed revision for the whole run, orders nodes with `networkx.topological_sort`, and executes each kind (Data_Source emits split rows; Preprocessor selects Feature_Schema columns in order; Organ_Node loads the estimator and emits proba + preds; Combiner calls `combine`; Output collects predictions)
    - Emit `node_state` events (Running → Healthy) per node, record `executed_node_ids`, per-node and total latency, and peak memory via `tracemalloc`; compute the Primary_Metric when the split has labels
    - Write one `HistoryRecord` per row per completed Organ_Node, only when `split == "history"`
    - _Requirements: 1.6, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.8, 6.1, 6.2, 7.1, 7.2, 7.4_
    - _Skills: networkx, clean-architecture, pandas-performance, numpy_

  - [ ]* 6.10 Write property test for topological execution order
    - **Property 16: Execution respects topological order**
    - Use generated graphs with fake organ estimators
    - **Validates: Requirements 5.1**
    - _Skills: python-testing, networkx_

  - [ ]* 6.11 Write property test for the row-count invariant
    - **Property 18: One prediction per input row**
    - **Validates: Requirements 5.5**
    - _Skills: python-testing_

  - [ ]* 6.12 Write property test for execution determinism
    - **Property 19: Execution is deterministic**
    - **Validates: Requirements 5.6**
    - _Skills: python-testing_

  - [ ]* 6.13 Write property test for the history record count
    - **Property 23: History record-count invariant**
    - **Validates: Requirements 7.4**
    - _Skills: python-testing_

  - [ ]* 6.14 Write unit tests for executor bookkeeping
    - Assert `executed_node_ids` equals the set of reached nodes; assert a run keeps its bound revision when a different revision is activated mid-run
    - _Requirements: 5.2, 5.3, 5.8_
    - _Skills: python-testing_

- [ ] 7. Implement revision storage, the event stream, and baseline API routes
  - [ ] 7.1 Implement the revision store
    - In `backend/src/dovetail/infra/revision_store.py`: write each accepted spec to `<data_dir>/revisions/<revision_id>.json` (write once, never overwrite); `get(revision_id)`, `list_ids()`; revision ids are monotonic (`rev-0001`, …) so demo runs are reproducible
    - _Requirements: 4.2, 10.3, 20.6_
    - _Skills: python, clean-architecture_

  - [ ]* 7.2 Write property test for revision retention
    - **Property 29: All accepted revisions are retained**
    - **Validates: Requirements 10.3**
    - _Skills: python-testing_

  - [ ] 7.3 Implement Run_Events, the event bus, and the WebSocket hub
    - In `backend/src/dovetail/domain/events.py`: `RunEvent` model with the event types from the design and a single `make_event(event_type, revision_id, run_id, node_ids, payload)` factory that stamps an ISO-8601 timestamp
    - In `backend/src/dovetail/api/events.py`: an `EventBus` that accepts events from worker threads (`loop.call_soon_threadsafe`) and fans them out to connected WebSocket clients, plus the `/events` WebSocket route
    - _Requirements: 16.1, 16.2_
    - _Skills: websocket-development, fastapi-python, clean-architecture_

  - [ ] 7.4 Implement the API application and baseline routes
    - In `backend/src/dovetail/api/state.py`: `AppState` holding the scenario, registry, executor, revision store, history store, event bus, `active_revision_id`, `last_working_revision_id`, `baseline_revision_id`, run results, and an `asyncio.Lock` for runs
    - In `backend/src/dovetail/domain/revisions.py`: pure `next_last_working(current_id, run_result)` that returns the run's revision id only for clean, fully covered runs
    - In `backend/src/dovetail/api/app.py` and `backend/src/dovetail/api/routers/`: `POST /scenario/load`, `POST /organs/train-base`, `GET /organs`, `POST /graph` (parse, validate, store, 201 with revision id or 422 with ordered errors), `POST /graph/{id}/activate` (emits `active_revision_changed`), `GET /graph/{id}`, `GET /graph/active`, `POST /runs` (runs in `run_in_threadpool` under the lock, emits `run_started`/`run_completed`, updates Last_Working_Revision), `GET /runs/{id}`, and `GET /comparison` returning the baseline row and the Majority_Class_Baseline with a `beats_majority` flag
    - Map `ScenarioConfigError`, `GraphSpecError`, and validation failures to 422 responses; enable CORS for the frontend origin only
    - _Requirements: 1.5, 2.7, 4.1, 4.2, 4.9, 5.2, 6.1, 6.3, 6.4, 10.1, 15.1, 15.2, 16.1, 16.2, 20.3_
    - _Skills: fastapi-python, clean-architecture, logging-best-practices_

  - [ ]* 7.5 Write property test for Last_Working_Revision tracking
    - **Property 28: Last working revision tracks only clean runs**
    - Generate sequences of clean, degraded, and failed run results against `next_last_working`
    - **Validates: Requirements 10.1**
    - _Skills: python-testing_

  - [ ]* 7.6 Write baseline integration tests
    - Through FastAPI `TestClient`: load scenario, train base organs, submit and activate the three-organ graph, run the Test_Split; assert one prediction per row, Vital_Signs present, `beats_majority` true, and the run finishes within 10 seconds
    - _Requirements: 5.5, 5.7, 6.1, 6.4_
    - _Skills: python-testing, fastapi-python_

  - [ ]* 7.7 Write unit tests for graph routes
    - Accepted spec returns a revision id (201); invalid spec returns ordered errors (422); activation sets the Active_Revision and emits `active_revision_changed`
    - _Requirements: 4.2, 4.9, 16.1_
    - _Skills: python-testing, fastapi-python_

- [ ] 8. Checkpoint - backend baseline
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-testing_

- [ ] 9. Build the Editor and connect the baseline flow
  - [ ] 9.1 Implement frontend types and the API client
    - In `frontend/src/lib/types.ts`: TypeScript mirrors of `GraphSpec`, `NodeContract`, `Port`, `PortType`, `NodeKind`, `OrganMetadata`, `RunEvent`, `VitalSigns`, `RunResult`, `RunComparisonRow`, `ValidationError`, and `NodeState` (`Idle | Running | Healthy | Degraded | Failed | Recovering`)
    - In `frontend/src/lib/api.ts`: typed fetch helpers for every baseline route from task 7.4
    - _Requirements: 3.1, 16.2_
    - _Skills: typescript-advanced-types_

  - [ ] 9.2 Implement the graph store
    - In `frontend/src/lib/store.ts`: a Zustand store with nodes, edges, displayed revision id, active and last working revision ids, node states and failure reasons, vital signs, run comparison, event log, connection status, validation highlights, and selected node id
    - Node-state updates replace node objects instead of mutating them
    - _Requirements: 16.3, 17.5_
    - _Skills: react-flow, typescript-advanced-types, vercel-react-best-practices_

  - [ ] 9.3 Implement the dark graphite theme and the five-region layout shell
    - In `frontend/src/app/globals.css` and the Tailwind config: graphite background (~`#16181C`), panel surfaces, body text tokens with at least 4.5:1 contrast, state colors (teal Healthy, amber Degraded, red Failed, blue Recovering, neutral Idle), monospace font token for port labels
    - In `frontend/src/components/layout/app-shell.tsx`: CSS grid with Top_Bar across the top, Organ_Library left, Canvas center, Inspector right, Event_Panel bottom, fitting one screen at widths ≥ 1280 px
    - _Requirements: 18.1, 18.6_
    - _Skills: frontend-design, tailwind-design-system, shadcn_

  - [ ] 9.4 Implement status badges and custom node components
    - In `frontend/src/components/canvas/status-badge.tsx`: icon + text + color for each Node_State (● Healthy, ◐ Degraded, ✕ Failed, ↻ Recovering, ○ Idle), with an `aria-label`
    - In `frontend/src/components/canvas/nodes/`: one component per NodeKind with typed, labeled `Handle`s (monospace port-type labels); Organ nodes show organ id, version, and family; the Combiner shows "k of n in"
    - Export `nodeTypes` as a module-level constant in `frontend/src/components/canvas/node-types.ts`
    - _Requirements: 17.2, 18.3, 18.4_
    - _Skills: react-flow, shadcn, vercel-composition-patterns_

  - [ ] 9.5 Implement the Canvas
    - In `frontend/src/components/canvas/canvas.tsx`: React Flow bound to the store; `isValidConnection` compares source and target port types and, on refusal, shows a message naming both types
    - Accept drops from the Organ_Library and create a node with the matching Node_Contract
    - Edge styles: animated highlight for edges data flowed along in the current run; failed-route edges leaving Failed nodes drawn dashed with an ✕ marker label in addition to red; nodes and edges named in validation errors get a highlight ring
    - _Requirements: 17.1, 17.3, 17.5, 18.5_
    - _Skills: react-flow, vercel-react-best-practices_

  - [ ] 9.6 Implement the Organ_Library panel
    - In `frontend/src/components/panels/organ-library.tsx`: draggable node types; registered organs with status icon, id, version, model family, and input/output port types; a "Transplant candidates" section (empty until task 13); a port-type legend
    - _Requirements: 2.7, 17.1_
    - _Skills: react-flow, shadcn, frontend-design_

  - [ ] 9.7 Implement the Inspector panel
    - In `frontend/src/components/panels/inspector.tsx`: for the selected node, its Node_State badge and failure reason, contract input/output ports, and for Organ_Nodes the organ id, version, family, feature count, class count, Feature_Schema, and Class_Ordering
    - Reserve an actions area for the Restore, Transplant, and Reconstruct controls added in later tasks
    - _Requirements: 17.6_
    - _Skills: shadcn, vercel-composition-patterns_

  - [ ] 9.8 Implement the Event_Panel
    - In `frontend/src/components/panels/event-panel.tsx`: an event log (type, timestamp, revision id, node ids) beside a Run_Comparison with rows for baseline, degraded, transplanted, and reconstructed; a Recharts bar chart of Primary_Metric with numeric value labels next to each bar, and the Majority_Class_Baseline when present
    - _Requirements: 15.2, 15.3, 15.4, 16.6_
    - _Skills: shadcn, frontend-design, vercel-react-best-practices_

  - [ ] 9.9 Implement the Event_Stream client
    - In `frontend/src/hooks/use-event-stream.ts`: connect to `/events`, apply each RunEvent to the store, and fetch `GET /graph/{id}` to replace the canvas graph when the event's revision id differs from the displayed one
    - On close, set the store's connection status to disconnected, reconnect with backoff, then fetch the active revision and current node states
    - _Requirements: 16.3, 16.4, 16.5, 16.6_
    - _Skills: websocket-development, typescript-advanced-types, vercel-react-best-practices_

  - [ ] 9.10 Implement graph actions
    - In `frontend/src/lib/graph-spec.ts`: pure conversion between React Flow nodes/edges and `GraphSpec`
    - In `frontend/src/hooks/use-graph-actions.ts`: submit (POST `/graph`; store the new revision id or the validation errors as highlights), activate, and run a split
    - _Requirements: 4.9, 17.4, 17.5_
    - _Skills: react-flow, typescript-advanced-types_

  - [ ] 9.11 Implement the Top_Bar
    - In `frontend/src/components/panels/top-bar.tsx`: active revision id, last working revision id, Submit, Run, and Rollback buttons (Rollback disabled until task 11), WebSocket connection indicator with text, and Vital_Signs: primary metric vs majority baseline, mean confidence, total latency, rows completed, peak memory
    - _Requirements: 6.5, 16.5, 18.2_
    - _Skills: shadcn, frontend-design_

  - [ ] 9.12 Compose the Editor page
    - In `frontend/src/app/page.tsx`: render the shell with all panels inside `ReactFlowProvider`, start the Event_Stream hook, and load organs, the active revision, and the comparison on mount
    - _Requirements: 18.1, 18.2, 16.3_
    - _Skills: react-flow, vercel-react-best-practices, vercel-composition-patterns_

  - [ ]* 9.13 Write component tests for nodes and connections
    - Port labels show port types; `isValidConnection` refuses mismatched types and shows both; each Node_State renders a distinct label and icon
    - _Requirements: 17.2, 17.3, 18.3, 18.4_
    - _Skills: react-flow_

  - [ ]* 9.14 Write component tests for panels
    - Top_Bar shows every Vital_Signs field; Inspector shows contract and organ metadata; Event_Panel renders comparison rows, the chart, and numeric values
    - _Requirements: 6.5, 15.2, 15.3, 15.4, 16.6, 17.6_
    - _Skills: shadcn_

  - [ ]* 9.15 Write a contrast test for the theme
    - Compute WCAG contrast ratios for the body text and background tokens and assert each is at least 4.5:1
    - _Requirements: 18.6_
    - _Skills: tailwind-design-system_

- [ ] 10. Checkpoint - baseline runnable from the Editor
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-testing_

- [ ] 11. Implement failure injection, fallback, and rollback
  - [ ] 11.1 Implement the Failure_Injector
    - In `backend/src/dovetail/services/failure_injector.py`: `disable_node(node_id)` and `restore_node(node_id)` maintain a disabled-node set; `make_artifact_unavailable(organ_id, version)` moves the artifact to `<data_dir>/quarantine/` and sets availability `unavailable`; `restore_artifact(...)` moves it back and sets `available`
    - Each change emits an `injection` RunEvent naming the node id and organ id
    - _Requirements: 8.1, 8.2, 8.4, 19.4_
    - _Skills: clean-architecture, python_

  - [ ] 11.2 Add health detection and the Fallback_Rule to the Executor
    - In `backend/src/dovetail/services/health.py`: `HealthMonitor` converts a disabled flag, a raised exception, or `ArtifactUnavailableError` into a `Failed` node state plus a `health` event (node id, organ id, reason, run id); `AdaptiveController` tracks failed nodes per run and tells the combiner which upstream outputs to use
    - In `backend/src/dovetail/services/executor.py`: wrap Organ_Node execution with the monitor; the Combiner averages only surviving outputs; set Combiner and Output to Degraded when fallback applies; emit a fallback event listing failed and surviving node ids; raise `NoSurvivingOrganError` and set Output Failed when no organ survives
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.7_
    - _Skills: clean-architecture, logging-best-practices, numpy_

  - [ ]* 11.3 Write property test for failure detection
    - **Property 24: Failure detection sets Failed and emits a Health_Event**
    - Generate the failure cause (disabled, raised error, unavailable artifact) and the failing node
    - **Validates: Requirements 8.1, 9.1**
    - _Skills: python-testing_

  - [ ]* 11.4 Write property test for fallback coverage
    - **Property 26: Fallback uses only surviving organs and still covers every row**
    - **Validates: Requirements 9.2, 9.4**
    - _Skills: python-testing_

  - [ ]* 11.5 Write property test for total organ loss
    - **Property 27: All organs failing ends the run with a no-surviving-organ error**
    - **Validates: Requirements 9.5**
    - _Skills: python-testing_

  - [ ] 11.6 Add failure, restore, and rollback API routes
    - In `backend/src/dovetail/api/routers/failures.py`: `POST /failures/disable-node`, `POST /failures/unavailable-artifact`, `POST /failures/restore`
    - `POST /rollback` sets the Last_Working_Revision as Active_Revision and emits `active_revision_changed`
    - In the runs route: label a degraded Test_Split run as the `degraded` comparison stage, store its revision as the degraded starting point for tasks 13 and 15, and report the Primary_Metric difference from the latest baseline run
    - _Requirements: 8.1, 8.2, 8.4, 9.6, 10.2, 15.2_
    - _Skills: fastapi-python_

  - [ ]* 11.7 Write unit tests for failure and rollback behavior
    - Injection event names the node and organ; Combiner and Output are Degraded under fallback; degraded-vs-baseline difference is reported; rollback activates the Last_Working_Revision and emits an event
    - _Requirements: 8.4, 9.3, 9.6, 9.7, 10.2_
    - _Skills: python-testing, fastapi-python_

  - [ ] 11.8 Add failure controls and degraded rendering to the Editor
    - Inspector: Disable node, Make artifact unavailable, and Restore controls for the selected Organ_Node; show the failure reason from the health event
    - Top_Bar: enable Rollback; Canvas: apply failed-route styling and the Combiner "k of n in" count from health and fallback events
    - Extend `frontend/src/lib/api.ts` with the new routes
    - _Requirements: 8.5, 9.3, 10.2, 18.5_
    - _Skills: react-flow, shadcn, typescript-advanced-types_

  - [ ]* 11.9 Write component tests for failure controls
    - Inspector failure controls call the right routes; a Failed node renders ✕ with the "Failed" label; failed-route edges render dashed with a marker
    - _Requirements: 8.5, 18.3, 18.5_
    - _Skills: react-flow_

- [ ] 12. Checkpoint - failure and fallback demo stage
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-testing_

- [ ] 13. Implement the transplant path
  - [ ] 13.1 Implement the Adapter
    - In `backend/src/dovetail/domain/adapter.py`: `Adapter` with `feature_permutation` and `class_permutation`, `apply_features`, `apply_classes`, `inverse()`; `build_adapter(candidate, target)` raises `IncompatibleCandidateError(missing_features, mismatched_classes)` when feature or class sets differ
    - _Requirements: 11.2, 11.3, 11.4, 11.5_
    - _Skills: numpy, clean-architecture_

  - [ ]* 13.2 Write property test for adapter alignment
    - **Property 30: Adapter aligns candidate probabilities to the target ordering**
    - **Validates: Requirements 11.2, 11.4**
    - _Skills: python-testing, numpy_

  - [ ]* 13.3 Write property test for adapter round-trip
    - **Property 31: Adapter class reordering round-trip**
    - **Validates: Requirements 11.5**
    - _Skills: python-testing, numpy_

  - [ ] 13.4 Train the Transplant_Candidate
    - In `backend/src/dovetail/services/trainer.py`: `train_transplant_candidate(scenario, differ_from)` trains a family or configuration that differs from the failed organ (for example `ExtraTreesClassifier`, or different hyperparameters) on the Training_Split
    - Train it on a permuted feature column order so the adapter path is exercised; register it as `candidate-<id>`
    - _Requirements: 1.6, 11.6_
    - _Skills: scikit-learn, pandas-performance_

  - [ ] 13.5 Implement the Transplant_Service
    - In `backend/src/dovetail/services/transplant.py`: `check` compares Feature_Schema, output port types, and Class_Ordering and returns a `CompatibilityReport` with the adapter mapping; `evaluate` scores candidate + adapter on the Validation_Split with the Primary_Metric; a pure `decide_transplant(score, threshold)`
    - `transplant` registers the adapted candidate (estimator wrapped with the Adapter) as a new organ version whose Feature_Schema and Class_Ordering match the target, derives a new revision from the degraded revision with the target node pointing at it, validates it, and activates it only on pass; on fail it leaves Active_Revision unchanged and returns score and threshold
    - Emit `transplant_step` events for check, evaluate, and activate
    - _Requirements: 11.1, 11.2, 11.3, 12.1, 12.2, 12.3, 16.1_
    - _Skills: scikit-learn, clean-architecture_

  - [ ]* 13.6 Write property test for incompatible candidates
    - **Property 32: Incompatible candidates are rejected**
    - **Validates: Requirements 11.3**
    - _Skills: python-testing_

  - [ ]* 13.7 Write property test for threshold-gated activation
    - **Property 33: Transplant activation follows the threshold**
    - **Validates: Requirements 12.2, 12.3**
    - _Skills: python-testing_

  - [ ] 13.8 Add transplant API routes and Recovering state
    - In `backend/src/dovetail/api/routers/transplant.py`: `POST /organs/train-candidate`, `POST /transplant` with `mode` `check`, `evaluate`, or `activate`; 422 for `IncompatibleCandidateError` listing missing features and mismatched classes
    - Track the transplanted node as Recovering after activation and switch it to Healthy after the first successful run; label the Test_Split run as the `transplanted` stage and report its difference from the degraded run
    - _Requirements: 11.1, 11.3, 12.1, 12.2, 12.3, 12.4, 12.5, 15.2_
    - _Skills: fastapi-python_

  - [ ]* 13.9 Write unit tests for transplant behavior
    - Recovering → Healthy transition; transplanted-vs-degraded difference is reported; candidate model family or configuration differs from the failed organ
    - _Requirements: 11.6, 12.4, 12.5_
    - _Skills: python-testing_

  - [ ]* 13.10 Write transplant integration test
    - Through `TestClient`: baseline → disable organ → degraded run → train candidate → check (adapter built) → evaluate → activate → Test_Split run improves on degraded
    - _Requirements: 11.1, 11.2, 12.1, 12.2, 12.5_
    - _Skills: python-testing, fastapi-python_

  - [ ] 13.11 Add transplant controls to the Editor
    - Organ_Library: list transplant candidates; Inspector: compatibility results, adapter mapping (feature and class reorderings), Validation_Split score vs threshold, and a Start transplant control; render the Recovering state on the canvas
    - Extend `frontend/src/lib/api.ts` with the transplant routes
    - _Requirements: 12.4, 12.6_
    - _Skills: react-flow, shadcn, typescript-advanced-types_

  - [ ]* 13.12 Write component tests for the transplant section
    - Inspector shows compatibility, adapter mapping, score, and control; Recovering renders ↻ with its label
    - _Requirements: 12.6, 18.4_
    - _Skills: react-flow_

- [ ] 14. Checkpoint - transplant demo stage
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-testing_

- [ ] 15. Implement the reconstruction path
  - [ ] 15.1 Implement reconstruction domain functions
    - In `backend/src/dovetail/domain/reconstruction.py`: `partition_history(records, seed, holdout_fraction)` split by row index; `agreement(student_preds, recorded_preds)`; `majority_prediction_agreement(train_records, holdout_records)`; `is_eligible(agreement, majority_agreement)` (strictly greater); `gap_recovery(baseline, degraded, reconstructed)` returning `None` when baseline ≤ degraded; `meets_recovery_threshold(gap, threshold)`
    - _Requirements: 13.3, 13.4, 14.1, 14.2, 14.3, 14.5, 14.6, 14.7_
    - _Skills: numpy, clean-architecture_

  - [ ]* 15.2 Write property test for the history partition
    - **Property 37: Student training/holdout partition is disjoint and deterministic**
    - **Validates: Requirements 13.3, 13.4**
    - _Skills: python-testing_

  - [ ]* 15.3 Write property test for agreement metrics
    - **Property 39: Agreement metrics are well-formed**
    - **Validates: Requirements 14.1**
    - _Skills: python-testing_

  - [ ]* 15.4 Write property test for student eligibility
    - **Property 40: Student eligibility follows agreement comparison**
    - **Validates: Requirements 14.2, 14.3**
    - _Skills: python-testing_

  - [ ]* 15.5 Write property test for gap recovery
    - **Property 41: Gap recovery formula with undefined guard**
    - **Validates: Requirements 14.5, 14.6**
    - _Skills: python-testing_

  - [ ] 15.6 Implement the Reconstruction_Trainer
    - In `backend/src/dovetail/services/reconstruction.py`: refuse with `ReconstructionPreconditionError` unless the organ is `unavailable`, and when the record count is below `min_history_records` (report available and required counts)
    - Read only that organ id + version's records; partition them; when probabilities exist, expand each row into one example per class with `sample_weight` equal to the recorded probability, otherwise fit on recorded predicted classes; never read scenario labels
    - Register the student with the failed organ's Feature_Schema and Class_Ordering and family `student`; compute Agreement and Majority_Prediction_Agreement; return eligible or rejected with both values; emit `reconstruction_step` events
    - _Requirements: 1.6, 13.1, 13.2, 13.3, 13.5, 13.6, 13.7, 13.8, 13.9, 14.1, 14.2, 14.3, 16.1_
    - _Skills: scikit-learn, numpy, clean-architecture_

  - [ ]* 15.7 Write property test for history scoping
    - **Property 34: Reconstruction trains only on the failed organ's own history**
    - **Validates: Requirements 13.1**
    - _Skills: python-testing_

  - [ ]* 15.8 Write property test for the availability precondition
    - **Property 35: Reconstruction requires an unavailable artifact**
    - **Validates: Requirements 13.2**
    - _Skills: python-testing_

  - [ ]* 15.9 Write property test for the record-count precondition
    - **Property 36: Reconstruction requires enough records**
    - **Validates: Requirements 13.8**
    - _Skills: python-testing_

  - [ ]* 15.10 Write property test for label exclusion
    - **Property 38: Student training excludes scenario labels**
    - Spy on the student's fit inputs and assert targets come only from recorded outputs
    - **Validates: Requirements 13.7**
    - _Skills: python-testing, scikit-learn_

  - [ ]* 15.11 Write unit tests for the Reconstruction_Trainer
    - Probability-present and classes-only distillation branches; student metadata (family `student`, schema, ordering); timed test asserting student training on real history finishes within 120 seconds
    - _Requirements: 13.5, 13.6, 13.9, 13.10_
    - _Skills: python-testing, scikit-learn_

  - [ ] 15.12 Add reconstruction API routes and comparison metrics
    - In `backend/src/dovetail/api/routers/reconstruct.py`: `POST /reconstruct` (422 for precondition errors) and `POST /reconstruct/{id}/activate`, which derives a revision from the stored degraded starting point (the same one the transplant used), validates it, and activates it
    - Label the Test_Split run as the `reconstructed` stage; extend `GET /comparison` with Agreement, Majority_Prediction_Agreement, Gap_Recovery (or an undefined flag with "no baseline-to-degraded gap"), and whether it meets `recovery_threshold`
    - _Requirements: 14.4, 14.5, 14.6, 14.7, 15.1, 15.2, 15.3_
    - _Skills: fastapi-python_

  - [ ]* 15.13 Write property test for Test_Split isolation
    - **Property 4: Test split is isolated from training and student history**
    - Instrument trainer, candidate evaluation, and reconstruction inputs on small generated scenarios and assert no Test_Split row index appears
    - **Validates: Requirements 1.6**
    - _Skills: python-testing, scikit-learn_

  - [ ]* 15.14 Write property test for identical comparison rows
    - **Property 42: Run comparison uses identical test rows**
    - **Validates: Requirements 15.1**
    - _Skills: python-testing_

  - [ ]* 15.15 Write reconstruction unit and integration tests
    - Activation derives from the transplant's degraded starting point; recovery-threshold report; full path through `TestClient`: history run → make artifact unavailable → reconstruct → eligible → activate → Test_Split run with Gap_Recovery
    - _Requirements: 13.1, 14.4, 14.5, 14.7_
    - _Skills: python-testing, fastapi-python_

  - [ ] 15.16 Add reconstruction controls to the Editor
    - Inspector: Reconstruct control (enabled when the artifact is unavailable), history record count vs minimum, Agreement vs Majority_Prediction_Agreement, eligible/rejected status, and an Activate student control
    - Event_Panel: show Agreement, Majority_Prediction_Agreement, and Gap_Recovery beside the comparison
    - Extend `frontend/src/lib/api.ts` with the reconstruction routes
    - _Requirements: 14.2, 14.3, 14.4, 15.3_
    - _Skills: shadcn, vercel-composition-patterns, typescript-advanced-types_

  - [ ]* 15.17 Write component tests for reconstruction UI
    - Inspector reconstruction section states; Event_Panel shows the three reconstruction values and the undefined Gap_Recovery message
    - _Requirements: 14.6, 15.3_
    - _Skills: shadcn_

- [ ] 16. Checkpoint - reconstruction demo stage
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-testing_

- [ ] 17. Implement the Demo_Sequence and the smoke suite
  - [ ] 17.1 Implement the DemoRunner
    - In `backend/src/dovetail/services/demo.py`: run baseline (beats majority), failure (disable one organ, history run before failure), fallback (degraded run covers every row and drops the metric), transplant (passes threshold, improves on degraded), reconstruction (student eligible, Gap_Recovery computed) in order
    - Stop with `DemoCheckFailure(step, measured, threshold)` when a check from Requirements 6, 9, 12, or 14 fails; `reset()` restores base organs and artifacts, re-enables nodes, and reactivates the baseline revision
    - _Requirements: 19.1, 19.3, 19.4_
    - _Skills: clean-architecture, python_

  - [ ] 17.2 Add demo API routes
    - In `backend/src/dovetail/api/routers/demo.py`: `POST /demo/run` and `POST /demo/reset`; emit one event per completed step with the step name, revision id, and Primary_Metric
    - _Requirements: 19.1, 19.2, 19.3, 19.4_
    - _Skills: fastapi-python, websocket-development_

  - [ ] 17.3 Add demo controls to the Editor
    - Top_Bar: Run demo and Reset demo buttons; Event_Panel: step entries with step name, revision id, and Primary_Metric, and a failed-check entry with measured value and threshold
    - _Requirements: 19.2, 19.3_
    - _Skills: shadcn, typescript-advanced-types_

  - [ ]* 17.4 Write Demo_Sequence integration tests
    - Step order; stop on a forced failing check; reset then rerun; two runs from reset produce identical per-step Primary_Metric values
    - _Requirements: 19.1, 19.2, 19.3, 19.4, 19.5_
    - _Skills: python-testing, fastapi-python_

  - [ ]* 17.5 Write property test for Run_Event fields
    - **Property 43: Every Run_Event carries its required fields**
    - Generate operation sequences (activate, run, inject, transplant step, reconstruction step) on a small scenario with a capturing emitter and check every captured event
    - **Validates: Requirements 16.1, 16.2**
    - _Skills: python-testing_

  - [ ] 17.6 Implement the Smoke_Test_Suite
    - In `backend/tests/smoke/test_smoke.py` (pytest marker `smoke`): drive training, failure injection, fallback, transplant, and reconstruction through the API on CPU; assert the default bind host is `127.0.0.1`; assert `backend/uv.lock` and `frontend/pnpm-lock.yaml` exist; assert every file written during the run is under the configured data directory
    - Add cross-platform commands (`uv run pytest -m smoke`, `pnpm test`, `pnpm e2e`) to `backend/pyproject.toml` and `frontend/package.json` scripts, and list them in a "Running locally" section of the root `README.md`
    - _Requirements: 20.1, 20.2, 20.3, 20.4, 20.5, 20.6_
    - _Skills: python-testing, fastapi-python, python-uv, pnpm_

  - [ ]* 17.7 Write Playwright end-to-end tests
    - Against a backend started with a temporary data directory: drag a node from the library onto the canvas; submit an invalid graph and see highlights; canvas node state updates within 1 second of a RunEvent; revision re-sync when an event names a different revision; disconnect indicator and resync after the backend WebSocket restarts
    - _Requirements: 16.3, 16.4, 16.5, 17.1, 17.4, 17.5_
    - _Skills: webapp-testing, react-flow, websocket-development_

- [ ] 18. Final checkpoint - full demo sequence
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-testing, webapp-testing_

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. Task 5.2 provides shared strategies and fakes for later property tests, so run it before any of 5.3–5.8 or 6.10–6.12.
- The Smoke_Test_Suite (17.6) is not optional because Requirement 20.4 requires it to exist.
- Transplanted organs are registered as adapted organ versions (candidate estimator wrapped with its Adapter) so derived revisions pass the feature-schema check without adding adapter fields to `GraphSpec`. This is an implementation choice within the design's Transplant_Service contract.
- The scenario thresholds in `scenario_config.json` should be calibrated once against the real Dry Bean runs in task 7.6 and 13.10 so the demo checks pass with margin.
- Property tests use small generated datasets where training is involved, so 100 examples stay fast. Timed budget tests (3.7, 7.6, 15.11) use the real dataset.
- Each task references specific acceptance criteria for traceability; checkpoints mark the end of each demo stage.
- Skills: each `_Skills:_` line names folders under `.kiro/skills/`. Load every listed `SKILL.md` before starting the task. `python-testing` covers pytest and Hypothesis. `pytorch`, `xgboost-lightgbm`, and `skill-creator` are out of MVP scope and are not paired with any task.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3"] },
    { "id": 1, "tasks": ["2.1", "3.1", "4.1", "6.1", "6.3", "6.6", "7.1", "7.3"] },
    { "id": 2, "tasks": ["2.2", "2.3", "2.4", "3.2", "3.3", "3.4", "4.2", "4.3", "5.1", "6.2", "6.4", "6.5", "6.7", "6.8", "7.2"] },
    { "id": 3, "tasks": ["3.5", "3.6", "3.7", "5.2", "6.9"] },
    { "id": 4, "tasks": ["5.3", "5.4", "5.5", "5.6", "5.7", "5.8", "6.10", "6.11", "6.12", "6.13", "6.14", "7.4"] },
    { "id": 5, "tasks": ["7.5", "7.6", "7.7"] },
    { "id": 6, "tasks": ["8"] },
    { "id": 7, "tasks": ["9.1", "9.3"] },
    { "id": 8, "tasks": ["9.2", "9.4"] },
    { "id": 9, "tasks": ["9.5", "9.6", "9.7", "9.8", "9.9", "9.10"] },
    { "id": 10, "tasks": ["9.11"] },
    { "id": 11, "tasks": ["9.12", "9.13", "9.14", "9.15"] },
    { "id": 12, "tasks": ["10"] },
    { "id": 13, "tasks": ["11.1"] },
    { "id": 14, "tasks": ["11.2"] },
    { "id": 15, "tasks": ["11.3", "11.4", "11.5", "11.6"] },
    { "id": 16, "tasks": ["11.7", "11.8"] },
    { "id": 17, "tasks": ["11.9"] },
    { "id": 18, "tasks": ["12"] },
    { "id": 19, "tasks": ["13.1", "13.4"] },
    { "id": 20, "tasks": ["13.2", "13.3", "13.5"] },
    { "id": 21, "tasks": ["13.6", "13.7", "13.8"] },
    { "id": 22, "tasks": ["13.9", "13.10", "13.11"] },
    { "id": 23, "tasks": ["13.12"] },
    { "id": 24, "tasks": ["14"] },
    { "id": 25, "tasks": ["15.1"] },
    { "id": 26, "tasks": ["15.2", "15.3", "15.4", "15.5", "15.6"] },
    { "id": 27, "tasks": ["15.7", "15.8", "15.9", "15.10", "15.11", "15.12"] },
    { "id": 28, "tasks": ["15.13", "15.14", "15.15", "15.16"] },
    { "id": 29, "tasks": ["15.17"] },
    { "id": 30, "tasks": ["16"] },
    { "id": 31, "tasks": ["17.1"] },
    { "id": 32, "tasks": ["17.2", "17.3"] },
    { "id": 33, "tasks": ["17.4", "17.5", "17.6", "17.7"] },
    { "id": 34, "tasks": ["18"] }
  ]
}
```
