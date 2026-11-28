# Dovetail

**Kiroween hackathon · Frankenstein category · Project specification**

## 1. Project overview

Dovetail is a local machine learning workbench where independently trained models act as interchangeable organs. The Frankenstein premise becomes an executable experiment: assemble a classifier, damage one component, watch the system adapt, transplant a substitute, then reconstruct part of the lost behavior from recorded experience.

The React Flow canvas is the editor and live view of the running system. Training, inference, failures, and recovery all happen in the backend. The complete experiment runs on CPU.

## 2. Core architecture

The editor sends a graph revision to FastAPI. The backend validates node contracts, edge types, and acyclicity before accepting it. A Python executor runs the accepted graph in dependency order. A typical graph routes tabular data through preprocessing, parallel classifiers, and a prediction combiner. The model registry tracks each organ's artifact, version, feature schema, and class ordering.

The adaptive controller consumes health events and activates a validated fallback when a model fails. Transplantation and reconstruction create candidate organs. The executor activates a candidate only after its contracts and evaluation pass, and retains the last working revision for rollback. Run events carry the active graph revision and node IDs so the canvas can report what actually ran.

```mermaid
flowchart LR
    UI["React Flow editor"] -->|"Graph revision and run commands"| API["FastAPI"]
    API --> EXEC["Graph validation and execution"]
    DATA["Tabular inputs"] --> EXEC
    EXEC --> MODELS["Versioned ML organs"]
    EXEC --> OUT["Predictions and run metrics"]
    EXEC --> MEM["SQLite inference history"]
    EXEC --> CTL["Adaptive controller"]
    CTL -->|"Validated fallback or replacement"| EXEC
    MEM --> REC["Reconstruction trainer"]
    REC -->|"Candidate organ"| MODELS
    OUT -->|"WebSocket run events"| UI
```

## 3. Biological concepts mapped to engineering

| Biological concept | Engineering mechanism |
|---|---|
| Organs, neurons, and synapses | Independently trained models, executable nodes, and typed data edges |
| Nervous system and brain | Graph executor and adaptive controller |
| Memory | Historical inputs and model outputs keyed by organ version and run |
| Immune response and trauma | Health checks and deliberate failure injection |
| Homeostasis and vital signs | Track accuracy where labels exist, confidence, latency, and resource use |
| Adaptation | Route around failed organs in the MVP. Add online learning later. |
| Transplantation | Validate and integrate a replacement model, with an adapter when needed |
| Regeneration | Train a new model to approximate recorded predictions |
| DNA | Serializable graph specification with node contracts and model references |

## 4. Core capabilities

1. **Assemble and run.** Train lightweight classifiers on a tabular dataset, wire them into the graph, and execute real predictions from the canvas.
2. **Observe and injure.** Stream node states and measured metrics. Disable an organ on demand. Corrupt inputs, shift distributions, and simulate resource limits in later experiments.
3. **Adapt.** Detect the failed node and route through surviving compatible organs. Recompute the ensemble from the outputs that actually arrived and expose the degraded state.
4. **Transplant.** Swap in a separately trained classifier. Check features, output shape, and class ordering. Align the outputs with a small adapter when required, evaluate the candidate, and activate it if it passes.
5. **Reconstruct.** Make the original artifact unavailable. Train a fresh student on historical input rows paired with the failed organ's recorded outputs. Use class probabilities for distillation when available and recorded class predictions otherwise. Measure agreement on a reserved history split and task accuracy on untouched labeled data.

## 5. Technology stack and portability

| Layer | Technology |
|---|---|
| Browser UI | Next.js, TypeScript, React Flow, Tailwind CSS, shadcn/ui, Recharts |
| Backend | Python, FastAPI, WebSockets |
| Execution and storage | NetworkX, a custom graph executor, SQLite, local model artifacts |
| Core ML | NumPy, Pandas, scikit-learn. Candidate classifiers include logistic regression, random forest, and histogram gradient boosting. |
| Extensions | XGBoost and PyTorch for additional models, River for online learning, contextual bandits for adaptive selection |
| Tooling | `uv` and `pnpm` for native setup, with Docker available as an option |

Target native Windows x86-64, macOS Apple Silicon and Intel, and Linux x86-64 and ARM64. Keep the core path independent of WSL, Docker, GPUs, paid APIs, and cloud services. CUDA and Apple Metal via PyTorch MPS are optional on supported configurations. The portability matrix is a release target that requires smoke testing.

## 6. Development phases

| Phase | Deliverable |
|---|---|
| 1 · Skeleton, organs, awakening | Build the editor and node contracts, register three trainable classifiers, and execute the first graph end to end on CPU. |
| 2 · Vital signs and trauma | Capture baseline metrics and historical predictions. Inject one organ failure and observe degraded execution. |
| 3 · Survival and surgery | Route around failure automatically. Validate, evaluate, and activate a compatible transplant. |
| 4 · Resurrection | Train a student from saved input/output pairs, compare recovery against the degraded run, and rehearse the demo. |
| 5 · Evolution, genetics, laboratory | Extend with online learning and adaptive optimization, graph import/export and cloning, then side-by-side organism experiments. |

Phases 1–4 are hackathon priorities. Phase 5 is follow-on work, with learning and graph portability ahead of multi-organism experiments.

## 7. UI direction

A professional node editor with a futuristic scientific laboratory aesthetic. Use a dark graphite canvas, restrained instrument colors, legible typography, and visible typed ports. Pair status color with text or icons so healthy, degraded, failed, and recovering states are distinguishable without color alone.

- **Top bar** shows the active revision, run controls, and measured vital signs.
- **Left library** lists organs and their supported inputs and outputs.
- **Center canvas** displays the executable graph and highlights active and failed routes.
- **Right inspector** shows the selected organ's contract, model version, and replacement controls.
- **Bottom panel** records execution and recovery events and compares baseline, degraded, transplanted, and reconstructed runs.

## 8. MVP boundaries

- One organism and one reproducible tabular classification scenario.
- Three interchangeable CPU classifiers with real training and inference.
- One failure injection, one automatic fallback rule, one transplant path, and one reconstruction path.
- One labeled evaluation split for before-and-after metrics, plus a separate archived holdout for reconstruction fidelity.
- Arbitrary model compatibility, large neural training, autonomous graph generation, and multi-organism experiments are outside the MVP.

## 9. Success criteria

Fix the dataset split, random seed, primary task metric, and acceptance thresholds before the demo. Use the same untouched labeled test split for all task comparisons. Record accuracy or macro-F1, latency, and completed predictions for each run. Use archived pairs disjoint from student training to measure agreement with the lost organ.

| Check | Passing evidence |
|---|---|
| Baseline | A CPU run trains and produces predictions that beat a majority-class baseline on the primary metric. |
| Failure and adaptation | Disabling the selected organ produces a measurable score drop while the automatic fallback still returns predictions for every test row. |
| Transplant | A compatible replacement handles live requests and improves the primary score over degraded operation. |
| Reconstruction | The original artifact is unavailable. The student exceeds majority-prediction agreement on the archived holdout, and the reconstructed graph recovers a measurable portion of the baseline-to-degraded task score gap. Evaluate it from the same degraded graph as the transplant. |
| Canvas and portability | The canvas matches backend revision and node events. Native CPU smoke tests on Windows, macOS, and Linux cover training, failure, fallback, transplant, and reconstruction. |

Demo sequence **baseline → failure → fallback → transplant → reconstruction**. Present measured results and graph changes. Describe Dovetail as a hackathon prototype and reserve originality claims for a separate review of related research and open-source work.

Source discussion [Kiro Hackathon Credit](chatgpt-conversation://6b0afbc0-cd70-83ec-a80a-65d76607b8d3).
