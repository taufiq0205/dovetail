"""DemoRunner: baseline -> failure -> fallback -> transplant -> reconstruction (R19.1, R19.3, R19.4)."""
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dovetail.api.state import StoredReconstruction
from dovetail.domain.events import make_event
from dovetail.domain.graph import parse_graph_spec
from dovetail.domain.metrics import majority_class_baseline
from dovetail.domain.reconstruction import gap_recovery
from dovetail.domain.revisions import next_last_working
from dovetail.domain.run import GraphRevision, RunResult
from dovetail.domain.validation import validate_graph
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.reconstruction import ReconstructionPreconditionError, ReconstructionTrainer
from dovetail.services.trainer import BASE_ORGANS, Trainer
from dovetail.services.transplant import TransplantService

if TYPE_CHECKING:
    from dovetail.api.state import AppState

STEPS = ("baseline", "failure", "fallback", "transplant", "reconstruction")
FAILED_NODE = "logreg"  # the organ the demo damages


class DemoSequenceComplete(Exception):
    """All five stages are already done; reset before stepping again."""


def next_stage(completed: Sequence[str]) -> str | None:
    """The stage after the completed prefix, or None once all five are done."""
    return STEPS[len(completed)] if len(completed) < len(STEPS) else None


class DemoCheckFailure(Exception):
    """A step's acceptance check failed; the sequence stops (R19.3)."""

    def __init__(self, step: str, measured: float, threshold: float) -> None:
        super().__init__(f"{step}: measured {measured} vs threshold {threshold}")
        self.step = step
        self.measured = measured
        self.threshold = threshold


@dataclass(frozen=True)
class StepResult:
    step: str
    revision_id: str
    primary_metric: float | None  # None for `failure`: it injects damage and runs no test pass
    detail: dict | None = None
    completed_predictions: int | None = None  # None for `failure`: no test pass


def _port(name: str, port_type: str) -> dict:
    return {"name": name, "port_type": port_type}


def _edge(eid: str, src: str, sp: str, dst: str, dp: str) -> dict:
    return {"edge_id": eid, "source_node": src, "source_port": sp,
            "target_node": dst, "target_port": dp}


def baseline_graph(versions: dict[str, int]) -> dict:
    """Source -> Preprocessor -> three Organs -> Combiner -> Output."""
    nodes = [
        {"node_id": "src", "kind": "Data_Source", "inputs": [],
         "outputs": [_port("out", "TabularFrame")]},
        {"node_id": "pre", "kind": "Preprocessor", "inputs": [_port("in", "TabularFrame")],
         "outputs": [_port("out", "FeatureMatrix")]},
        {"node_id": "cmb", "kind": "Combiner",
         "inputs": [_port(f"in{i}", "ClassProbabilities") for i in range(len(BASE_ORGANS))],
         "outputs": [_port("out", "ClassProbabilities")]},
        {"node_id": "out", "kind": "Output",
         "inputs": [_port("in", "ClassProbabilities")], "outputs": []},
    ]
    edges = [_edge("e0", "src", "out", "pre", "in"), _edge("e9", "cmb", "out", "out", "in")]
    for i, oid in enumerate(BASE_ORGANS):
        nodes.append({"node_id": oid, "kind": "Organ_Node", "organ_id": oid,
                      "organ_version": versions[oid],
                      "inputs": [_port("in", "FeatureMatrix")],
                      "outputs": [_port("out", "ClassProbabilities")]})
        edges += [_edge(f"a{i}", "pre", "out", oid, "in"),
                  _edge(f"b{i}", oid, "out", "cmb", f"in{i}")]
    return {"nodes": nodes, "edges": edges}


class DemoRunner:
    """Drives the existing services over `AppState`. Synchronous; the caller serializes runs."""

    def __init__(self, state: "AppState",
                 on_step: Callable[[StepResult], None] | None = None) -> None:
        self._s = state
        self._on_step = on_step or (lambda _: None)

    # -- public ---------------------------------------------------------------------------

    def run(self) -> list[StepResult]:
        """Run every step from a reset state; raises DemoCheckFailure at the first failed check."""
        self._prepare()
        self.reset()
        return [self._advance() for _ in STEPS]

    def step(self) -> StepResult:
        """Run the next stage; the first call prepares and resets (R1.1, R1.9)."""
        s = self._s
        if not s.demo_completed:
            self._prepare()
            self.reset()
        if next_stage(s.demo_completed) is None:
            raise DemoSequenceComplete
        return self._advance()

    def reset(self) -> None:
        """Restore base organs and artifacts, re-enable nodes, reactivate the baseline revision."""
        s = self._s
        s.demo_completed.clear()
        s.failure_injected_at = None
        s.repair_started_from.clear()
        s.distillation = None
        if s.demo_revision_id is None:  # nothing has run yet
            return
        spec = s.revisions.get(s.demo_revision_id)
        for node in spec.nodes:
            if node.kind != "Organ_Node":
                continue
            s.injector.restore_artifact(node.organ_id, node.organ_version, node_id=node.node_id)
            s.injector.restore_node(node.node_id, organ_id=node.organ_id)
        s.history.clear()  # a rerun records its own history, so reruns match (R19.5)
        s.reconstructions.clear()
        s.last_reconstruction_id = s.recovering_node_id = None
        s.baseline_revision_id = s.baseline_run_id = None
        s.degraded_revision_id = s.degraded_run_id = None
        s.transplanted_revision_id = s.transplanted_run_id = None
        s.reconstructed_revision_id = s.reconstructed_run_id = None
        s.last_working_revision_id = s.demo_revision_id
        self._activate(s.demo_revision_id, "demo_reset")

    def _advance(self) -> StepResult:
        """Run the next stage; record it only on success, so a failed check leaves state as is."""
        s = self._s
        name = next_stage(s.demo_completed)
        if name is None:
            raise DemoSequenceComplete
        result = getattr(self, f"_{name}")()
        assert result.step == name
        s.demo_completed.append(name)
        self._on_step(result)
        return result

    # -- setup ----------------------------------------------------------------------------

    def _prepare(self) -> None:
        """Load the scenario, train base organs, and store the baseline revision, once each."""
        s = self._s
        if s.scenario is None:
            s.scenario = load_scenario(s.data_dir / "scenario" / "scenario_config.json",
                                       s.data_dir)
        if s.demo_revision_id is not None:
            return
        # Version 1 of each base organ; train only when the registry has none.
        existing = {o.organ_id: o.version for o in s.registry.list_organs()
                    if o.organ_id in BASE_ORGANS and o.version == 1}
        if set(existing) != set(BASE_ORGANS):
            existing = {o.organ_id: o.version
                        for o in Trainer(s.registry).train_base_organs(s.scenario)}
        spec = parse_graph_spec(baseline_graph(existing))
        s.demo_revision_id = s.revisions.add(spec)

    # -- steps ----------------------------------------------------------------------------

    def _baseline(self) -> StepResult:
        s, cfg = self._s, self._s.scenario.config
        result = self._test_run()
        s.baseline_revision_id, s.baseline_run_id = result.revision_id, result.run_id
        splits = s.scenario.splits
        majority = majority_class_baseline(
            splits["train"][cfg.label_column], splits["test"][cfg.label_column],
            cfg.primary_metric)
        metric = self._metric(result)
        self._check("baseline", metric > majority, metric, majority)  # R6.4
        return StepResult("baseline", result.revision_id, metric, {"majority_class": majority},
                          result.vital_signs.completed_predictions)

    def _failure(self) -> StepResult:
        s = self._s
        # History is recorded while every organ still works; reconstruction needs it later.
        self._run("history")
        organ_id, version = s.organ_for_node(FAILED_NODE)
        s.failure_injected_at = s.injector.disable_node(FAILED_NODE, organ_id=organ_id)
        s.injector.make_artifact_unavailable(organ_id, version, node_id=FAILED_NODE)
        return StepResult("failure", s.active_revision_id, None, {"node_id": FAILED_NODE})

    def _fallback(self) -> StepResult:
        s = self._s
        result = self._test_run()
        s.degraded_revision_id, s.degraded_run_id = result.revision_id, result.run_id
        baseline = self._metric(s.run_results[s.baseline_run_id])
        metric = self._metric(result)
        rows = len(s.scenario.splits["test"])
        result.metric_diff_vs_baseline = metric - baseline
        self._check("fallback", result.degraded, 0.0, 1.0)  # R9.1, R9.3
        self._check("fallback", result.vital_signs.completed_predictions == rows,
                    result.vital_signs.completed_predictions, rows)  # R9.4
        self._check("fallback", metric < baseline, metric, baseline)  # the metric drops
        return StepResult("fallback", result.revision_id, metric,
                          {"failed_node_ids": result.failed_node_ids},
                          result.vital_signs.completed_predictions)

    def _transplant(self) -> StepResult:
        s, scenario = self._s, self._s.scenario
        degraded = GraphRevision(revision_id=s.degraded_revision_id,
                                 spec=s.revisions.get(s.degraded_revision_id))
        organ_id, _ = s.organ_for_node(FAILED_NODE)
        candidate = Trainer(s.registry).train_transplant_candidate(scenario, organ_id)
        svc = TransplantService(s.registry, s.revisions, s.bus,
                                lambda rid: self._activate(rid, "transplant"))
        out = svc.transplant(candidate, FAILED_NODE, degraded, scenario)
        self._check("transplant", out.activated, out.score, out.threshold)  # R12.2, R12.3
        s.injector.restore_node(FAILED_NODE)  # the failed organ is replaced
        s.repair_started_from["transplanted"] = s.degraded_revision_id
        s.transplanted_revision_id, s.recovering_node_id = out.revision_id, FAILED_NODE
        result = self._test_run()
        s.transplanted_run_id = result.run_id
        degraded_metric = self._metric(s.run_results[s.degraded_run_id])
        metric = self._metric(result)
        result.metric_diff_vs_degraded = metric - degraded_metric
        self._mark_recovered(result)
        self._check("transplant", metric > degraded_metric, metric, degraded_metric)  # R12.4
        return StepResult("transplant", result.revision_id, metric, {"score": out.score},
                          result.vital_signs.completed_predictions)

    def _reconstruction(self) -> StepResult:
        s, scenario = self._s, self._s.scenario
        # Same degraded starting point as the transplant (R14.4); the transplant left logreg healthy.
        degraded_spec = s.revisions.get(s.degraded_revision_id)
        node = next(n for n in degraded_spec.nodes if n.node_id == FAILED_NODE)
        trainer = ReconstructionTrainer(s.registry, s.history, s.bus,
                                        revision_id=s.active_revision_id or "")
        try:
            out = trainer.reconstruct(node.organ_id, node.organ_version, scenario)
        except ReconstructionPreconditionError as exc:
            self._check("reconstruction", False, float(exc.available or 0),
                        float(exc.required or 0))
            raise  # unreachable: _check raised
        # Stored before the check so /comparison shows agreement even if the check fails.
        recon_id = f"recon-{len(s.reconstructions) + 1:04d}"
        s.reconstructions[recon_id] = StoredReconstruction(out, node.organ_id, node.organ_version)
        s.last_reconstruction_id = recon_id
        self._check("reconstruction", out.eligible, out.agreement, out.majority_agreement)  # R14.2
        spec = degraded_spec.model_copy(update={"nodes": [
            n.model_copy(update={"organ_id": out.organ_id, "organ_version": out.organ_version})
            if n.node_id == FAILED_NODE else n for n in degraded_spec.nodes]})
        checked = validate_graph(spec, s.registry.snapshot(), list(scenario.config.feature_columns))
        self._check("reconstruction", checked.accepted, float(len(checked.errors)), 0.0)  # R14.4
        new_id = s.revisions.add(spec)
        s.repair_started_from["reconstructed"] = s.degraded_revision_id
        self._activate(new_id, "reconstruction")
        s.reconstructed_revision_id, s.recovering_node_id = new_id, FAILED_NODE
        result = self._test_run()
        s.reconstructed_run_id = result.run_id
        self._mark_recovered(result)
        scores = [self._metric(s.run_results[i]) for i in
                  (s.baseline_run_id, s.degraded_run_id, s.reconstructed_run_id)]
        gap = gap_recovery(*scores)  # R14.5
        self._check("reconstruction", gap is not None, scores[0] - scores[1], 0.0)  # R14.6
        if os.environ.get("DOVETAIL_DISTILLATION_COMPARE") == "1":
            self._compare_distillation(trainer, node, degraded_spec, out, scores[2])
        return StepResult("reconstruction", new_id, scores[2], {
            "gap_recovery": gap, "agreement": out.agreement,
            "majority_agreement": out.majority_agreement,
            "meets_recovery_threshold": gap >= scenario.config.recovery_threshold},
            result.vital_signs.completed_predictions)

    def _compare_distillation(self, trainer: ReconstructionTrainer, node, degraded_spec,
                              soft, soft_metric: float) -> None:
        """Train the hard-label student on the same partition and score both (R10.1, R10.2)."""
        s, scenario = self._s, self._s.scenario
        hard = trainer.reconstruct(node.organ_id, node.organ_version, scenario, hard_labels=True)
        spec = degraded_spec.model_copy(update={"nodes": [
            n.model_copy(update={"organ_id": hard.organ_id, "organ_version": hard.organ_version})
            if n.node_id == FAILED_NODE else n for n in degraded_spec.nodes]})
        revision_id = s.revisions.add(spec)
        run_id = f"run-{len(s.run_results) + 1:04d}"
        result = s.executor.run(GraphRevision(revision_id=revision_id, spec=spec), scenario,
                                "test", run_id, s.bus)
        s.run_results[run_id] = result
        s.distillation = {
            "soft": {"agreement": soft.agreement, "macro_f1": soft_metric},
            "hard": {"agreement": hard.agreement, "macro_f1": self._metric(result)}}

    # -- helpers --------------------------------------------------------------------------

    def _run(self, split: str) -> RunResult:
        s = self._s
        revision_id = s.active_revision_id
        revision = GraphRevision(revision_id=revision_id, spec=s.revisions.get(revision_id))
        run_id = f"run-{len(s.run_results) + 1:04d}"
        result = s.executor.run(revision, s.scenario, split, run_id, s.bus)
        s.run_results[run_id] = result
        s.last_working_revision_id = next_last_working(
            s.last_working_revision_id, result, len(s.scenario.splits[split]))
        return result

    def _test_run(self) -> RunResult:
        return self._run("test")

    def _mark_recovered(self, result: RunResult) -> None:
        """The recovering node turns Healthy after its first non-degraded run (R12.4)."""
        s = self._s
        if s.recovering_node_id and not result.degraded:
            s.bus(make_event("node_state", result.revision_id, result.run_id,
                             [s.recovering_node_id], {"state": "Healthy"}))
            s.recovering_node_id = None

    def _activate(self, revision_id: str, reason: str) -> None:
        s = self._s
        previous, s.active_revision_id = s.active_revision_id, revision_id
        s.bus(make_event("active_revision_changed", revision_id, None, [],
                         {"previous_revision_id": previous, "reason": reason}))

    @staticmethod
    def _metric(result: RunResult) -> float:
        metric = result.vital_signs.primary_metric
        if metric is None:  # the test split is always labeled
            raise ValueError(f"run {result.run_id} has no Primary_Metric")
        return metric

    @staticmethod
    def _check(step: str, ok: bool, measured: float, threshold: float) -> None:
        if not ok:
            raise DemoCheckFailure(step, float(measured), float(threshold))
