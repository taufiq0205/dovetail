import { NodeChangeset } from "@xyflow/react";
import { beforeEach, describe, expect, it } from "vitest";

import { useGraphStore } from "./store";
import type { GraphRevision, RunEvent } from "./types";

const revision: GraphRevision = {
  revision_id: "r1",
  spec: {
    nodes: [
      { node_id: "src", kind: "Data_Source", inputs: [], outputs: [{ name: "rows", port_type: "TabularFrame" }] },
      { node_id: "prep", kind: "Preprocessor", inputs: [{ name: "rows", port_type: "TabularFrame" }], outputs: [] },
    ],
    edges: [{ edge_id: "e1", source_node: "src", source_port: "rows", target_node: "prep", target_port: "rows" }],
  },
};

const initial = useGraphStore.getState();
beforeEach(() => useGraphStore.setState(initial, true));

describe("graph store", () => {
  it("loads a revision into React Flow nodes and edges", () => {
    useGraphStore.getState().loadRevision(revision);
    const s = useGraphStore.getState();
    expect(s.displayedRevisionId).toBe("r1");
    expect(s.nodes.map((n) => [n.id, n.type, n.data.state])).toEqual([
      ["src", "Data_Source", "Idle"],
      ["prep", "Preprocessor", "Idle"],
    ]);
    expect(s.edges[0]).toMatchObject({ id: "e1", source: "src", sourceHandle: "rows", target: "prep", targetHandle: "rows" });
  });

  it("replaces only the updated node object on a state change", () => {
    useGraphStore.getState().loadRevision(revision);
    const [srcBefore, prepBefore] = useGraphStore.getState().nodes;

    useGraphStore.getState().setNodeState("src", "Failed", "disabled");
    const s = useGraphStore.getState();
    const [srcAfter, prepAfter] = s.nodes;

    expect(srcAfter).not.toBe(srcBefore);
    expect(srcAfter.data).not.toBe(srcBefore.data);
    expect(srcBefore.data.state).toBe("Idle");
    expect(srcAfter.data).toMatchObject({ state: "Failed", failureReason: "disabled" });
    expect(prepAfter).toBe(prepBefore);
    expect(s.nodeStates.src).toBe("Failed");
    expect(s.failureReasons.src).toBe("disabled");

    useGraphStore.getState().setNodeState("src", "Healthy");
    expect(useGraphStore.getState().failureReasons).toEqual({});
  });

  it("keeps node positions across revision reloads", () => {
    useGraphStore.getState().loadRevision(revision);
    useGraphStore.getState().onNodesChange(new NodeChangeset([{ type: "position", id: "prep", position: { x: 5, y: 7 } }]));
    useGraphStore.getState().loadRevision({ ...revision, revision_id: "r2" });
    expect(useGraphStore.getState().nodes[1].position).toEqual({ x: 5, y: 7 });
  });

  it("adds dropped nodes and connected edges, keeping modelFamily across reloads", () => {
    useGraphStore.getState().loadRevision(revision);
    const contract = { node_id: "lr", kind: "Organ_Node" as const, inputs: [], outputs: [], organ_id: "lr", organ_version: 1 };
    useGraphStore.getState().addNode({
      id: "lr", type: "Organ_Node", position: { x: 0, y: 0 },
      data: { contract, state: "Idle", failureReason: null, modelFamily: "logistic_regression" },
    });
    useGraphStore.getState().onConnect({ source: "src", sourceHandle: "rows", target: "lr", targetHandle: "in" });
    expect(useGraphStore.getState().edges).toHaveLength(2);

    useGraphStore.getState().loadRevision({ revision_id: "r2", spec: { nodes: [contract], edges: [] } });
    expect(useGraphStore.getState().nodes[0].data).toMatchObject({ modelFamily: "logistic_regression", failureReason: null });
  });
});

describe("applyRunEvent", () => {
  const event = (over: Partial<RunEvent>): RunEvent => ({
    event_type: "node_state", revision_id: "r1", run_id: "run-0001",
    node_ids: [], timestamp: "2026-01-01T00:00:00Z", payload: {}, ...over,
  });

  it("logs the event, applies node state + reason, and tracks revision ids and vitals", () => {
    useGraphStore.getState().loadRevision(revision);
    const vitals = { primary_metric: 0.9, mean_confidence: 0.8, total_latency_ms: 3, per_node_latency_ms: {}, completed_predictions: 10, peak_memory_bytes: 1 };
    useGraphStore.getState().applyRunEvent(event({
      node_ids: ["prep"], payload: { state: "Failed", reason: "disabled", vital_signs: vitals, last_working_revision_id: "r0" },
    }));
    const s = useGraphStore.getState();
    expect(s.events).toHaveLength(1);
    expect(s.nodes[1].data).toMatchObject({ state: "Failed", failureReason: "disabled" });
    expect(s.nodes[0].data.state).toBe("Idle");
    expect(s).toMatchObject({ activeRevisionId: "r1", lastWorkingRevisionId: "r0", vitalSigns: vitals, failureReasons: { prep: "disabled" } });
  });

  it("resets every node to Idle on run_started and ignores unknown states", () => {
    useGraphStore.getState().loadRevision(revision);
    useGraphStore.getState().setNodeState("src", "Failed", "boom");
    useGraphStore.getState().applyRunEvent(event({ event_type: "run_started", payload: { split: "test" } }));
    let s = useGraphStore.getState();
    expect(s.nodes.map((n) => n.data.state)).toEqual(["Idle", "Idle"]);
    expect(s.failureReasons).toEqual({});
    useGraphStore.getState().applyRunEvent(event({ node_ids: ["src"], payload: { state: "Exploded" } }));
    s = useGraphStore.getState();
    expect(s.nodes[0].data.state).toBe("Idle");
    expect(s.events).toHaveLength(2);
  });
});
describe("demo events", () => {
  it("logs demo_check_failed without clearing the active revision", () => {
    useGraphStore.setState({ activeRevisionId: "r1" });
    useGraphStore.getState().applyRunEvent({
      event_type: "demo_check_failed", revision_id: "", run_id: null, node_ids: [],
      timestamp: "2026-01-01T10:00:00Z", payload: { step: "fallback", measured: 0.5, threshold: 0.6 },
    });
    const s = useGraphStore.getState();
    expect(s.activeRevisionId).toBe("r1");
    expect(s.events).toHaveLength(1);
  });
  it("resetSession returns to the empty start state", () => {
    const st = useGraphStore.getState();
    st.loadRevision(revision);
    st.setDemoCompleted(["baseline"]);
    st.setGuideDismissed(true);
    st.setRevisionIds({ active: "r1" });
    st.resetSession();
    const s = useGraphStore.getState();
    expect([s.nodes, s.edges, s.demoCompleted, s.events]).toEqual([[], [], [], []]);
    expect([s.activeRevisionId, s.comparison, s.guideDismissed]).toEqual([null, null, false]);
  });
});
