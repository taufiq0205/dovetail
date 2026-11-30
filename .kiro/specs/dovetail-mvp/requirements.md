# Requirements Document

## Introduction

Dovetail is a local machine learning workbench in which independently trained classifiers act as interchangeable "organs" wired together in a node graph. A React Flow editor in the browser authors and displays the graph. A FastAPI backend validates graph revisions, executes them on CPU, records inference history, injects failures, routes around failed organs, transplants replacement organs, and reconstructs a lost organ by training a student model on the lost organ's recorded outputs.

This document covers the hackathon MVP, which corresponds to Phases 1–4 of DOVETAIL.md:

1. Skeleton, organs, awakening: editor, node contracts, three trainable classifiers, first end-to-end CPU run.
2. Vital signs and trauma: baseline metrics, recorded inference history, one injected organ failure, observable degraded execution.
3. Survival and surgery: automatic fallback around the failed organ, then validation, evaluation, and activation of a compatible transplant.
4. Resurrection: a student organ trained from recorded input/output pairs, compared against the degraded run, plus a rehearsable demo sequence.

The MVP is bounded to one organism (one graph), one reproducible tabular classification scenario, three CPU classifiers, one failure injection, one automatic fallback rule, one transplant path, and one reconstruction path. The demo sequence is baseline → failure → fallback → transplant → reconstruction.

### Problem Statement

Prediction systems built from several models are usually deployed and reasoned about as one monolithic unit. When one component model fails, loses its artifact, or must be replaced, it is hard to see which component broke, keep serving predictions from the components that still work, confirm that a substitute model accepts the same features and produces the same output shape and class ordering, or recover the lost model's behavior once its artifact is gone. Common tooling rarely shows this degradation and recovery in one place with measured before-and-after numbers.

This affects ML practitioners and experimenters who compose or maintain multi-model classifiers, and hackathon judges and demo audiences who need to see the behavior happen on a real graph instead of hearing it described. Without such a view, the consequences are:

- Silent degradation: a failed component lowers quality without a visible signal of what failed or by how much.
- Unvalidated swaps: a replacement model with reordered features or classes can produce wrong predictions without raising an error.
- Lost behavior: when a model artifact is gone, no path exists to rebuild that model's behavior from what the system already observed.
- No evidence: without fixed splits and recorded metrics, claims of recovery cannot be checked.

The MVP addresses the problem when it demonstrates the success criteria in DOVETAIL.md section 9 with measured values on the same untouched Test_Split:

- Baseline: the assembled Organism beats the Majority_Class_Baseline on the Primary_Metric (Requirement 6).
- Failure and fallback: disabling one Organ causes a measurable Primary_Metric drop while the Fallback_Rule still returns a prediction for every test row (Requirements 8 and 9).
- Transplant: a compatible, evaluated Transplant_Candidate serves live runs and improves the Primary_Metric over the degraded run (Requirements 11 and 12).
- Reconstruction: with the original artifact unavailable, the Student_Organ exceeds the Majority_Prediction_Agreement on the Archived_Holdout and recovers part of the baseline-to-degraded gap, starting from the same degraded Graph_Revision as the transplant (Requirements 13 and 14).
- Observability and portability: the Canvas reflects backend Graph_Revision and Node events, and native CPU smoke tests cover the full Demo_Sequence (Requirements 16, 19, and 20).

The problem is framed by these constraints: local operation on CPU only, one reproducible tabular classification Scenario, and no cloud, GPU, or container dependency. Dovetail is a hackathon prototype and makes no claim of originality.

### Out of Scope

The following items are excluded from this specification and are deferred to Phase 5 or later:

- Online learning (including River) and adaptive optimization (including contextual bandits for organ selection).
- Graph import/export as a user-facing feature, graph cloning, and side-by-side or multi-organism experiments.
- Additional model families such as XGBoost and PyTorch models, large neural network training, and GPU acceleration (CUDA, Apple Metal/MPS).
- Arbitrary model compatibility beyond the adapter described in Requirement 11, and autonomous graph generation.
- Failure modes other than disabling an organ and making an organ artifact unavailable (input corruption, distribution shift, simulated resource limits).
- Docker packaging as a required path. Docker MAY be offered as an optional convenience and is not covered by these requirements.
- Claims of originality. Dovetail is presented as a hackathon prototype.

## Glossary

- **Dovetail**: The complete MVP system, consisting of the Editor, the API, and all backend components defined in this glossary.
- **Editor**: The Next.js and React Flow browser application used to author, run, and observe the Organism.
- **Canvas**: The center region of the Editor that displays the executable graph of the active Graph_Revision.
- **Top_Bar**: The Editor region that shows the active Graph_Revision identifier, run controls, and Vital_Signs.
- **Organ_Library**: The left Editor region that lists available Node types and registered Organs with their input and output Port types.
- **Inspector**: The right Editor region that shows the selected Node's Node_Contract, Organ version, and replacement controls.
- **Event_Panel**: The bottom Editor region that lists Run_Events and shows the Run_Comparison.
- **API**: The FastAPI backend service that exposes HTTP endpoints and the WebSocket Event_Stream to the Editor.
- **Organism**: The single graph of Nodes and Edges that Dovetail manages in the MVP.
- **Node**: An executable unit in the Organism. MVP Node kinds are Data_Source, Preprocessor, Organ_Node, Combiner, and Output.
- **Data_Source**: A Node that emits rows of a named Scenario split as a tabular frame.
- **Preprocessor**: A Node that transforms a tabular frame into a feature matrix according to the Scenario feature schema.
- **Organ**: An independently trained classifier with a registered artifact, version, Feature_Schema, and Class_Ordering.
- **Organ_Node**: A Node that runs one Organ and emits class probabilities and class predictions.
- **Combiner**: A Node that combines the outputs of its upstream Organ_Nodes into one prediction per input row.
- **Output**: A terminal Node that collects final predictions for a run.
- **Port**: A typed input or output of a Node. MVP Port types are TabularFrame, FeatureMatrix, ClassProbabilities, and ClassPredictions.
- **Edge**: A directed connection from an output Port of one Node to an input Port of another Node.
- **Node_Contract**: The declaration of a Node's kind, input Ports, output Ports, and, for Organ_Nodes, the referenced Organ identifier and version.
- **Feature_Schema**: The ordered list of feature names and data types that an Organ accepts.
- **Class_Ordering**: The ordered list of class labels that defines the column order of an Organ's class probability output.
- **Graph_Spec**: The serializable JSON document describing an Organism's Nodes, Node_Contracts, Edges, and Organ references (the Organism's "DNA").
- **Graph_Spec_Parser**: The backend component that parses a JSON document into a Graph_Spec object.
- **Graph_Spec_Printer**: The backend component that serializes a Graph_Spec object into a JSON document.
- **Graph_Revision**: An immutable, versioned Graph_Spec accepted by the Graph_Validator and identified by a unique revision identifier.
- **Active_Revision**: The Graph_Revision that the Executor uses for new runs.
- **Last_Working_Revision**: The most recent Graph_Revision whose run completed with a prediction for every input row and no Node in the Failed state.
- **Graph_Validator**: The backend component that checks a submitted Graph_Spec for Node_Contract validity, Edge Port type compatibility, Organ reference validity, and acyclicity.
- **Executor**: The backend component that runs the Active_Revision in dependency order over the rows of a Scenario split.
- **Model_Registry**: The backend component that stores and retrieves Organ artifacts and Organ metadata (identifier, version, model family, Feature_Schema, Class_Ordering, artifact location, availability status).
- **Trainer**: The backend component that trains the three base Organs and the Transplant_Candidate on the Scenario training split.
- **Scenario**: The single reproducible tabular classification task used by the MVP, defined by the Scenario_Config.
- **Scenario_Config**: The versioned configuration file that fixes the dataset, random seed, split definitions, primary metric, and acceptance thresholds.
- **Training_Split**: The labeled Scenario split used to train Organs.
- **Validation_Split**: The labeled Scenario split used to evaluate a Candidate_Organ before activation.
- **Test_Split**: The untouched labeled Scenario split used for all task metric comparisons between runs.
- **History_Split**: The Scenario split whose rows are run through the Organism to populate the Inference_History. Labels of the History_Split are excluded from student training.
- **Primary_Metric**: The task metric declared in the Scenario_Config, either accuracy or macro-F1.
- **Majority_Class_Baseline**: The Primary_Metric score obtained on the Test_Split by predicting the most frequent Training_Split class for every row.
- **Inference_History**: The SQLite store of input rows and per-Organ outputs keyed by run identifier, Graph_Revision identifier, Node identifier, Organ identifier, and Organ version.
- **Failure_Injector**: The backend component that disables an Organ_Node on demand or makes an Organ artifact unavailable.
- **Health_Monitor**: The backend component that checks each Organ_Node during a run and emits a Health_Event when an Organ_Node fails.
- **Health_Event**: A record stating that an Organ_Node failed, including the Node identifier, Organ identifier, failure reason, and run identifier.
- **Adaptive_Controller**: The backend component that consumes Health_Events and applies the Fallback_Rule.
- **Fallback_Rule**: The single MVP rule by which the Combiner recomputes its output using only the Organ_Node outputs that arrived for the current run.
- **Node_State**: The status of a Node during or after a run: Idle, Running, Healthy, Degraded, Failed, or Recovering.
- **Candidate_Organ**: An Organ proposed to replace a failed Organ, produced by the Transplant_Service or the Reconstruction_Trainer, which is inactive until activation.
- **Transplant_Service**: The backend component that checks a Candidate_Organ's compatibility with a target Organ_Node, builds an Adapter when required, evaluates the Candidate_Organ, and activates it when the evaluation passes.
- **Transplant_Candidate**: A separately trained classifier, of a model family or configuration different from the failed Organ, used as the Candidate_Organ in the transplant path.
- **Adapter**: A small mapping that reorders or renames input features and reorders class probability columns so that a Candidate_Organ matches the target Organ_Node's Feature_Schema and Class_Ordering.
- **Reconstruction_Trainer**: The backend component that trains a Student_Organ from Inference_History records of a failed Organ.
- **Student_Organ**: A Candidate_Organ trained by the Reconstruction_Trainer to approximate a failed Organ's recorded outputs.
- **Student_Training_Partition**: The subset of a failed Organ's Inference_History records used to train the Student_Organ.
- **Archived_Holdout**: The subset of a failed Organ's Inference_History records, disjoint from the Student_Training_Partition, used only to measure Student_Organ agreement.
- **Agreement**: The fraction of Archived_Holdout rows for which the Student_Organ's predicted class equals the failed Organ's recorded predicted class.
- **Majority_Prediction_Agreement**: The Agreement obtained by predicting, for every Archived_Holdout row, the class that the failed Organ predicted most often in the Student_Training_Partition.
- **Gap_Recovery**: The value (reconstructed score − degraded score) / (baseline score − degraded score), computed with the Primary_Metric on the Test_Split.
- **Vital_Signs**: The measured run metrics: Primary_Metric (when labels exist), mean prediction confidence, per-Node and total latency, completed prediction count, and backend process peak memory.
- **Run_Event**: A message describing a run, Node, health, transplant, or reconstruction occurrence, carrying the Active_Revision identifier, the run identifier, and the affected Node identifiers.
- **Event_Stream**: The WebSocket channel through which the API sends Run_Events to the Editor.
- **Run_Comparison**: The table of Vital_Signs for the baseline, degraded, transplanted, and reconstructed runs on the Test_Split.
- **Demo_Sequence**: The ordered experiment baseline → failure → fallback → transplant → reconstruction.
- **Smoke_Test_Suite**: The automated native CPU test suite that exercises training, failure, fallback, transplant, and reconstruction.

## Requirements

### Requirement 1: Reproducible Scenario

**User Story:** As an experimenter, I want the dataset, splits, seed, metric, and thresholds fixed before the demo, so that every comparison between runs is reproducible and fair.

#### Acceptance Criteria

1. THE Scenario_Config SHALL declare the dataset identifier, the random seed, the row proportions of the Training_Split, Validation_Split, Test_Split, and History_Split, the Primary_Metric, the transplant acceptance threshold (Requirement 12), the minimum Inference_History record count for reconstruction (Requirement 13), and the reconstruction recovery threshold (Requirement 14).
2. THE Dovetail SHALL load the Scenario dataset from files stored in the workspace without network access.
3. WHEN the Scenario is loaded, THE Dovetail SHALL partition the dataset rows into a Training_Split, a Validation_Split, a Test_Split, and a History_Split that are pairwise disjoint.
4. FOR ALL loads of the Scenario with the same Scenario_Config and dataset files, THE Dovetail SHALL produce identical row assignments for each split (determinism property).
5. IF the Scenario_Config is missing a required field or declares split proportions that do not sum to 1.0, THEN THE Dovetail SHALL refuse to start the Scenario and report the invalid field name.
6. THE Dovetail SHALL use the Test_Split exclusively for task metric evaluation and SHALL exclude Test_Split rows from Organ training, Candidate_Organ evaluation, and Inference_History used for student training.

### Requirement 2: Organ Training and Registration

**User Story:** As an experimenter, I want three lightweight classifiers trained on CPU and registered with their contracts, so that I can wire them into the Organism as interchangeable organs.

#### Acceptance Criteria

1. WHEN the experimenter requests base Organ training, THE Trainer SHALL train a logistic regression Organ, a random forest Organ, and a histogram gradient boosting Organ on the Training_Split using the Scenario_Config random seed.
2. WHEN the Trainer finishes training an Organ, THE Model_Registry SHALL store the Organ artifact on local disk and record the Organ identifier, version, model family, Feature_Schema, Class_Ordering, artifact location, and availability status.
3. WHEN an Organ with an existing identifier is retrained, THE Model_Registry SHALL assign a new version and retain the metadata of earlier versions.
4. FOR ALL registered Organs, loading the stored artifact SHALL produce class probabilities identical to those of the in-memory Organ on the same input rows (artifact round-trip property).
5. FOR ALL Organs trained twice with the same Scenario_Config, THE Trainer SHALL produce Organs that return identical predictions on the Test_Split (determinism property).
6. THE Trainer SHALL complete training of the three base Organs within 120 seconds on a CPU-only machine with 4 CPU cores.
7. WHEN the Organ_Library is opened, THE Editor SHALL list each registered Organ with the Organ identifier, version, model family, input Port types, and output Port types.

### Requirement 3: Graph Specification Serialization

**User Story:** As a developer, I want the Organism described by a serializable Graph_Spec, so that the Editor and backend exchange an exact, lossless description of the graph.

#### Acceptance Criteria

1. WHEN a JSON document conforming to the Graph_Spec schema is provided, THE Graph_Spec_Parser SHALL parse the document into a Graph_Spec object.
2. IF a JSON document is malformed or violates the Graph_Spec schema, THEN THE Graph_Spec_Parser SHALL return an error that identifies the JSON path of each violation.
3. THE Graph_Spec_Printer SHALL serialize Graph_Spec objects into JSON documents that conform to the Graph_Spec schema.
4. FOR ALL valid Graph_Spec objects, printing then parsing then printing SHALL produce a JSON document equal to the first printed document (round-trip property).
5. THE Graph_Spec SHALL record, for each Organ_Node, the referenced Organ identifier and Organ version.

### Requirement 4: Graph Revision Validation

**User Story:** As an experimenter, I want the backend to reject invalid graphs before they run, so that execution only uses graphs whose contracts and connections are sound.

#### Acceptance Criteria

1. WHEN the Editor submits a Graph_Spec, THE Graph_Validator SHALL check Node_Contract validity, Edge Port type compatibility, Organ reference validity, and acyclicity before the API accepts the Graph_Spec.
2. WHEN a submitted Graph_Spec passes all Graph_Validator checks, THE API SHALL store the Graph_Spec as a new immutable Graph_Revision and return the new revision identifier.
3. IF an Edge connects Ports of different Port types, THEN THE Graph_Validator SHALL reject the Graph_Spec and report the Edge identifier and both Port types.
4. IF the submitted Graph_Spec contains a directed cycle, THEN THE Graph_Validator SHALL reject the Graph_Spec and report the Node identifiers that form the cycle.
5. IF an Organ_Node references an Organ identifier or version that is absent from the Model_Registry, THEN THE Graph_Validator SHALL reject the Graph_Spec and report the Node identifier and the missing reference.
6. IF an Organ_Node's Organ Feature_Schema differs from the Feature_Schema emitted by the upstream Preprocessor, THEN THE Graph_Validator SHALL reject the Graph_Spec and report the mismatched feature names.
7. IF a required input Port of a Node has no incoming Edge, THEN THE Graph_Validator SHALL reject the Graph_Spec and report the Node identifier and Port name.
8. FOR ALL Graph_Specs, validating the same Graph_Spec twice SHALL produce the same accept or reject outcome and the same set of reported errors (idempotence property).
9. WHEN the experimenter activates an accepted Graph_Revision, THE API SHALL set that Graph_Revision as the Active_Revision.

### Requirement 5: Graph Execution

**User Story:** As an experimenter, I want to run the accepted graph and get real predictions, so that the Organism produces measurable behavior from the canvas.

#### Acceptance Criteria

1. WHEN the experimenter starts a run on a named Scenario split, THE Executor SHALL execute each Node of the Active_Revision after all Nodes upstream of that Node have completed.
2. WHEN a run starts, THE Executor SHALL bind the run to the Active_Revision identifier at run start and SHALL use that Graph_Revision for the whole run.
3. WHEN the Active_Revision changes during a run, THE Executor SHALL complete the in-progress run on the Graph_Revision bound at run start and SHALL use the new Active_Revision for the next run.
4. WHEN all upstream Organ_Nodes of the Combiner complete, THE Combiner SHALL produce one predicted class and one class probability vector per input row by averaging the upstream class probability vectors aligned by Class_Ordering.
5. FOR ALL completed runs, THE Executor SHALL return exactly one prediction for each input row of the selected Scenario split (row count invariant).
6. FOR ALL runs on the same Graph_Revision, Organ versions, and Scenario split, THE Executor SHALL return identical predictions (determinism property).
7. THE Executor SHALL complete a run of the three-Organ Organism over the Test_Split within 10 seconds on a CPU-only machine with 4 CPU cores.
8. WHEN a run completes, THE Executor SHALL record the set of Node identifiers that executed in the run.

### Requirement 6: Vital Signs and Baseline

**User Story:** As an experimenter, I want measured vital signs for every run, so that I can prove the baseline works and quantify later damage and recovery.

#### Acceptance Criteria

1. WHEN a run completes, THE Executor SHALL compute the Vital_Signs for the run and store the Vital_Signs with the run identifier and Graph_Revision identifier.
2. WHERE the run's Scenario split has labels, THE Executor SHALL compute the Primary_Metric from the run predictions and the split labels.
3. THE Executor SHALL compute the Majority_Class_Baseline from the Training_Split class frequencies and the Test_Split labels.
4. WHEN a baseline run on the Test_Split completes, THE Executor SHALL report whether the baseline Primary_Metric exceeds the Majority_Class_Baseline.
5. WHEN a run completes, THE Top_Bar SHALL display the run's Primary_Metric, mean prediction confidence, total latency, completed prediction count, and peak memory.

### Requirement 7: Inference History Recording

**User Story:** As an experimenter, I want the Organism to remember what each organ saw and said, so that a lost organ can later be reconstructed from experience.

#### Acceptance Criteria

1. WHEN an Organ_Node completes on a row during a run, THE Executor SHALL write to the Inference_History the input row, the Organ_Node's predicted class, the run identifier, the Graph_Revision identifier, the Node identifier, the Organ identifier, and the Organ version.
2. WHERE an Organ exposes class probabilities, THE Executor SHALL also write the Organ's class probability vector and Class_Ordering to the Inference_History record.
3. FOR ALL Inference_History records, reading a record back SHALL return input values, predicted class, and class probabilities equal to the values written (storage round-trip property).
4. WHEN a run over the History_Split completes, THE Inference_History SHALL contain one record per History_Split row for each Organ_Node that completed in the run.
5. THE Inference_History SHALL persist records in a local SQLite database file so that records remain available after the API process restarts.

### Requirement 8: Failure Injection

**User Story:** As an experimenter, I want to injure a selected organ on demand, so that I can observe how the Organism behaves under trauma.

#### Acceptance Criteria

1. WHEN the experimenter disables an Organ_Node, THE Failure_Injector SHALL mark the Organ_Node as disabled and cause the Organ_Node to fail on its next execution.
2. WHEN the experimenter makes an Organ artifact unavailable, THE Failure_Injector SHALL move the artifact out of the Model_Registry storage location and THE Model_Registry SHALL set the Organ availability status to unavailable.
3. IF any component requests an Organ artifact whose availability status is unavailable, THEN THE Model_Registry SHALL return an artifact-unavailable error.
4. WHEN the Failure_Injector changes an Organ_Node or Organ status, THE API SHALL emit a Run_Event naming the affected Node identifier and Organ identifier.
5. THE Inspector SHALL provide controls to disable the selected Organ_Node and to make the selected Organ artifact unavailable.

### Requirement 9: Health Detection and Automatic Fallback

**User Story:** As an experimenter, I want the Organism to detect the failed organ and keep predicting with the surviving organs, so that damage degrades the system instead of stopping it.

#### Acceptance Criteria

1. IF an Organ_Node raises an error, is disabled, or references an unavailable Organ artifact during a run, THEN THE Health_Monitor SHALL set the Organ_Node's Node_State to Failed and emit a Health_Event.
2. WHEN the Adaptive_Controller receives a Health_Event for an Organ_Node upstream of the Combiner, THE Adaptive_Controller SHALL apply the Fallback_Rule so that the Combiner averages only the class probability vectors of the upstream Organ_Nodes that completed in the current run.
3. WHILE the Fallback_Rule is applied, THE Executor SHALL set the Combiner and Output Node_States to Degraded.
4. WHILE the Fallback_Rule is applied and at least one upstream Organ_Node of the Combiner completes, THE Executor SHALL return a prediction for every input row of the selected Scenario split.
5. IF every upstream Organ_Node of the Combiner fails in a run, THEN THE Executor SHALL end the run with a no-surviving-organ error and set the Output Node_State to Failed.
6. WHEN a degraded run completes on the Test_Split, THE Executor SHALL report the Primary_Metric difference between the degraded run and the most recent baseline run.
7. WHEN the Fallback_Rule is applied, THE API SHALL emit a Run_Event listing the failed Node identifiers and the surviving Node identifiers whose outputs the Combiner used.

### Requirement 10: Revision Retention and Rollback

**User Story:** As an experimenter, I want the last working graph kept available, so that I can return to a known good state when a change makes things worse.

#### Acceptance Criteria

1. WHEN a run completes with a prediction for every input row and no Node in the Failed state, THE API SHALL record that run's Graph_Revision as the Last_Working_Revision.
2. WHEN the experimenter requests rollback, THE API SHALL set the Last_Working_Revision as the Active_Revision and emit a Run_Event with the new Active_Revision identifier.
3. THE API SHALL retain every accepted Graph_Revision so that any earlier Graph_Revision identifier remains retrievable.

### Requirement 11: Transplant Compatibility and Adapter

**User Story:** As an experimenter, I want a separately trained classifier checked against the failed organ's contract and adapted when needed, so that an incompatible replacement cannot silently corrupt predictions.

#### Acceptance Criteria

1. WHEN the experimenter selects a Transplant_Candidate for a target Organ_Node, THE Transplant_Service SHALL compare the Transplant_Candidate's Feature_Schema, output Port types, and Class_Ordering against the target Organ_Node's Organ.
2. IF the Transplant_Candidate's Feature_Schema contains the same feature names as the target Organ's Feature_Schema in a different order, or the Transplant_Candidate's Class_Ordering contains the same classes in a different order, THEN THE Transplant_Service SHALL build an Adapter that maps the Transplant_Candidate to the target Organ's Feature_Schema and Class_Ordering.
3. IF the Transplant_Candidate's Feature_Schema lacks a feature required by the target Organ, or the Transplant_Candidate's Class_Ordering contains a different set of classes, THEN THE Transplant_Service SHALL reject the Transplant_Candidate and report each missing feature or mismatched class.
4. FOR ALL Transplant_Candidates with a permuted Class_Ordering, the Adapter output class probability vector for each row SHALL equal the Transplant_Candidate probability vector reordered to the target Class_Ordering (adapter invariant property).
5. FOR ALL Adapters, applying the Adapter's class reordering followed by the inverse reordering SHALL return the original class probability vector (round-trip property).
6. THE Trainer SHALL train the MVP Transplant_Candidate on the Training_Split with a model family or hyperparameter configuration different from the failed Organ.

### Requirement 12: Transplant Evaluation and Activation

**User Story:** As an experimenter, I want a replacement organ activated only after it passes evaluation, so that the transplant improves on degraded operation instead of making it worse.

#### Acceptance Criteria

1. WHEN a Transplant_Candidate passes the compatibility checks, THE Transplant_Service SHALL evaluate the Transplant_Candidate, with the Adapter when one exists, on the Validation_Split using the Primary_Metric.
2. WHEN the Transplant_Candidate's Validation_Split Primary_Metric meets the transplant acceptance threshold in the Scenario_Config, THE Transplant_Service SHALL create a new Graph_Revision derived from the degraded Active_Revision in which the target Organ_Node references the Transplant_Candidate, submit the Graph_Revision to the Graph_Validator, and set the Graph_Revision as the Active_Revision after validation passes.
3. IF the Transplant_Candidate's Validation_Split Primary_Metric is below the transplant acceptance threshold, THEN THE Transplant_Service SHALL leave the Active_Revision unchanged and report the measured score and the threshold.
4. WHEN the transplanted Graph_Revision becomes the Active_Revision, THE Executor SHALL route subsequent run requests through the Transplant_Candidate and set the target Organ_Node's Node_State to Recovering until the first successful run completes, then to Healthy.
5. WHEN a transplanted run completes on the Test_Split, THE Executor SHALL report the Primary_Metric difference between the transplanted run and the degraded run.
6. THE Inspector SHALL display, for the selected Organ_Node, the compatibility check results, the Adapter mapping when one exists, the Validation_Split score, and a control to start the transplant.

### Requirement 13: Organ Reconstruction

**User Story:** As an experimenter, I want a new organ trained only from the lost organ's recorded experience, so that I can regenerate part of the lost behavior without the original artifact.

#### Acceptance Criteria

1. WHEN the experimenter starts reconstruction for a failed Organ whose availability status is unavailable, THE Reconstruction_Trainer SHALL train a Student_Organ using only Inference_History records of that Organ identifier and version.
2. IF the experimenter starts reconstruction for an Organ whose availability status is available, THEN THE Reconstruction_Trainer SHALL refuse to start and report that the original artifact must be made unavailable first.
3. WHEN reconstruction starts, THE Reconstruction_Trainer SHALL partition the failed Organ's Inference_History records into a Student_Training_Partition and an Archived_Holdout using the Scenario_Config random seed.
4. FOR ALL reconstructions, the Student_Training_Partition and the Archived_Holdout SHALL share no input row (disjointness invariant).
5. WHERE the failed Organ's Inference_History records contain class probability vectors, THE Reconstruction_Trainer SHALL train the Student_Organ to match the recorded class probability vectors.
6. WHERE the failed Organ's Inference_History records contain only predicted classes, THE Reconstruction_Trainer SHALL train the Student_Organ on the recorded predicted classes.
7. THE Reconstruction_Trainer SHALL use the failed Organ's recorded outputs as training targets and SHALL exclude Scenario labels from Student_Organ training.
8. IF the failed Organ has fewer Inference_History records than the minimum record count in the Scenario_Config, THEN THE Reconstruction_Trainer SHALL refuse to start and report the available and required record counts.
9. WHEN Student_Organ training finishes, THE Model_Registry SHALL register the Student_Organ with the failed Organ's Feature_Schema and Class_Ordering and a model family recorded as student.
10. THE Reconstruction_Trainer SHALL complete Student_Organ training within 120 seconds on a CPU-only machine with 4 CPU cores.

### Requirement 14: Reconstruction Evaluation and Activation

**User Story:** As an experimenter, I want the student measured against both the lost organ and the task, so that I can show how much of the lost behavior was actually recovered.

#### Acceptance Criteria

1. WHEN Student_Organ training finishes, THE Reconstruction_Trainer SHALL compute the Student_Organ's Agreement and the Majority_Prediction_Agreement on the Archived_Holdout.
2. WHEN the Student_Organ's Agreement exceeds the Majority_Prediction_Agreement, THE Reconstruction_Trainer SHALL mark the Student_Organ as eligible for activation.
3. IF the Student_Organ's Agreement is less than or equal to the Majority_Prediction_Agreement, THEN THE Reconstruction_Trainer SHALL mark the Student_Organ as rejected and report both agreement values.
4. WHEN the experimenter activates an eligible Student_Organ, THE API SHALL create a new Graph_Revision derived from the same degraded Graph_Revision used as the transplant starting point, in which the target Organ_Node references the Student_Organ, and set the Graph_Revision as the Active_Revision after the Graph_Validator accepts the Graph_Revision.
5. WHEN a reconstructed run completes on the Test_Split, THE Executor SHALL compute the Gap_Recovery from the baseline, degraded, and reconstructed Primary_Metric scores.
6. IF the baseline Primary_Metric is less than or equal to the degraded Primary_Metric, THEN THE Executor SHALL report Gap_Recovery as undefined and state that no baseline-to-degraded gap exists.
7. WHEN the Gap_Recovery is computed, THE Executor SHALL report whether the Gap_Recovery meets the reconstruction recovery threshold in the Scenario_Config.

### Requirement 15: Run Comparison

**User Story:** As a demo audience member, I want baseline, degraded, transplanted, and reconstructed runs compared side by side, so that the effect of each stage is visible in measured numbers.

#### Acceptance Criteria

1. THE Executor SHALL evaluate the baseline, degraded, transplanted, and reconstructed runs on the same Test_Split rows.
2. WHEN a baseline, degraded, transplanted, or reconstructed run completes on the Test_Split, THE Event_Panel SHALL add or update the corresponding Run_Comparison row with the Graph_Revision identifier, Primary_Metric, total latency, and completed prediction count.
3. THE Event_Panel SHALL display the Majority_Class_Baseline, the Student_Organ Agreement, the Majority_Prediction_Agreement, and the Gap_Recovery alongside the Run_Comparison when those values exist.
4. THE Event_Panel SHALL display Primary_Metric values in the Run_Comparison as charts and as numeric values.

### Requirement 16: Run Event Streaming

**User Story:** As an experimenter, I want the canvas driven by backend events, so that what I see on the canvas reflects what actually ran.

#### Acceptance Criteria

1. WHEN a run starts, a Node changes Node_State, a Health_Event occurs, the Active_Revision changes, a transplant step completes, a reconstruction step completes, or a run completes, THE API SHALL send a Run_Event over the Event_Stream.
2. THE API SHALL include in every Run_Event the Active_Revision identifier, the run identifier when a run exists, the affected Node identifiers, an event type, and a timestamp.
3. WHEN the Editor receives a Run_Event, THE Canvas SHALL update the affected Nodes within 1 second of the Run_Event timestamp.
4. IF the Editor receives a Run_Event whose Graph_Revision identifier differs from the Graph_Revision displayed on the Canvas, THEN THE Editor SHALL fetch the referenced Graph_Revision from the API and display that Graph_Revision on the Canvas.
5. IF the Event_Stream connection closes, THEN THE Editor SHALL show a disconnected indicator in the Top_Bar, reconnect, and fetch the Active_Revision and current Node_States after reconnection.
6. WHEN a Run_Event is received, THE Event_Panel SHALL append an entry showing the event type, timestamp, Graph_Revision identifier, and affected Node identifiers.

### Requirement 17: Graph Authoring in the Editor

**User Story:** As an experimenter, I want to assemble the Organism by placing nodes and connecting typed ports, so that I can build and modify the classifier graph visually.

#### Acceptance Criteria

1. WHEN the experimenter drags a Node type or registered Organ from the Organ_Library onto the Canvas, THE Editor SHALL add a Node with the corresponding Node_Contract.
2. THE Canvas SHALL display each Port with a visible label of the Port type.
3. WHEN the experimenter attempts to connect two Ports of different Port types, THE Editor SHALL refuse the connection and display the two Port types.
4. WHEN the experimenter submits the graph, THE Editor SHALL send the Graph_Spec to the API and display either the new Graph_Revision identifier or each validation error reported by the Graph_Validator.
5. WHEN a validation error references a Node or Edge identifier, THE Canvas SHALL highlight the referenced Node or Edge.
6. WHEN the experimenter selects a Node, THE Inspector SHALL display the Node's Node_Contract and, for an Organ_Node, the Organ identifier, version, model family, Feature_Schema, and Class_Ordering.

### Requirement 18: Editor Layout and Status Presentation

**User Story:** As an experimenter, I want a professional laboratory-style workspace with unambiguous status indicators, so that I can read the Organism's condition at a glance, including without relying on color.

#### Acceptance Criteria

1. THE Editor SHALL arrange the Top_Bar, Organ_Library, Canvas, Inspector, and Event_Panel in a single-screen layout at viewport widths of 1280 pixels and above.
2. THE Top_Bar SHALL display the Active_Revision identifier, run controls, and the Vital_Signs of the most recent run.
3. THE Canvas SHALL display each Node's Node_State as a text label and an icon in addition to a status color.
4. THE Canvas SHALL render the Healthy, Degraded, Failed, and Recovering Node_States with distinct text labels and distinct icons.
5. WHILE a run is in progress, THE Canvas SHALL highlight the Edges along which data flowed in the current run and mark Edges leaving Failed Nodes with a failed-route style that includes a non-color indicator.
6. THE Editor SHALL render a dark graphite theme in which body text has a contrast ratio of at least 4.5:1 against its background.

### Requirement 19: Demo Sequence

**User Story:** As a presenter, I want to rehearse and run the full experiment in a fixed order, so that the demo reliably shows baseline, failure, fallback, transplant, and reconstruction with measured results.

#### Acceptance Criteria

1. THE Dovetail SHALL provide a Demo_Sequence that runs the steps baseline, failure, fallback, transplant, and reconstruction in that order using the Scenario_Config.
2. WHEN a Demo_Sequence step completes, THE Event_Panel SHALL show the step name, the resulting Graph_Revision identifier, and the measured Primary_Metric for that step.
3. IF a Demo_Sequence step fails an acceptance check from Requirements 6, 9, 12, or 14, THEN THE Dovetail SHALL stop the Demo_Sequence and report the failed check with the measured value and threshold.
4. WHEN the experimenter resets the Demo_Sequence, THE Dovetail SHALL restore the base Organs, artifacts, and baseline Graph_Revision so that the Demo_Sequence can run again from the baseline step.
5. FOR ALL repeated Demo_Sequence runs from reset with the same Scenario_Config, THE Dovetail SHALL produce identical Primary_Metric values for each step (reproducibility property).

### Requirement 20: Portability and Local Operation

**User Story:** As a developer, I want Dovetail to run natively on common laptops without cloud, GPU, or container dependencies, so that anyone can reproduce the experiment locally.

#### Acceptance Criteria

1. THE Dovetail SHALL run the complete Demo_Sequence on CPU without a GPU, Docker, WSL, paid APIs, or cloud services.
2. THE Dovetail SHALL manage backend dependencies with uv and frontend dependencies with pnpm, each with a committed lockfile.
3. THE API SHALL bind to the loopback interface by default.
4. THE Smoke_Test_Suite SHALL exercise training, failure injection, fallback, transplant, and reconstruction through the API on CPU.
5. THE Smoke_Test_Suite SHALL run natively with documented commands on Windows x86-64, macOS on Apple Silicon and Intel, and Linux on x86-64 and ARM64.
6. THE Dovetail SHALL store Organ artifacts, the Inference_History database, and Graph_Revisions under a single configurable local data directory.
