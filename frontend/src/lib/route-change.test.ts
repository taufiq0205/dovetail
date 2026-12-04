import { describe, expect, it } from "vitest";

import { styleEdges } from "@/components/canvas/canvas";

import { runEventPatch, useGraphStore } from "./store";
import type { EventType, GraphRevision, NodeContract, RunEvent } from "./types";

// Mirrors backend baseline_graph (services/demo.py): src -> pre -> 3 organs -> cmb -> out.
const port = (name: string, port_type: string) => ({ name, port_type });
const edge = (edge_id: string, s: string, sp: string, t: string, tp: string) => ({
  edge_id, source_node: s, source_port: sp, target_node: t, target_port: tp,
});
const organs = ["logreg", "randforest", "histgb"];
const nodes = [
  { node_id: "src", kind: "Data_Source", inputs: [], outputs: [port("out", "TabularFrame")] },
  { node_id: "pre", kind: "Preprocessor", inputs: [port("in", "TabularFrame")], outputs: [port("out", "FeatureMatrix")] },
  { node_id: "cmb", kind: "Combiner", inputs: organs.map((_, i) => port(`in${i}`, "ClassProbabilities")), outputs: [port("out", "ClassProbabilities")] },
  { node_id: "out", kind: "Output", inputs: [port("in", "ClassProbabilities")], outputs: [] },
  ...organs.map((o) => ({
    node_id: o, kind: "Organ_Node", organ_id: o, organ_version: 1,
    inputs: [port("in", "FeatureMatrix")], outputs: [port("out", "ClassProbabilities")],
  })),
] as NodeContract[];
const edges = [
  edge("e0", "src", "out", "pre", "in"),
  edge("e9", "cmb", "out", "out", "in"),
  ...organs.flatMap((o, i) => [edge(`a${i}`, "pre", "out", o, "in"), edge(`b${i}`, o, "out", "cmb", `in${i}`)]),
];
const revision: GraphRevision = { revision_id: "r1", spec: { nodes, edges } };

const event = (event_type: EventType, node_ids: string[], payload: Record<string, unknown>): RunEvent => ({
  event_type, revision_id: "r1", run_id: null, node_ids, timestamp: "t", payload,
});
const apply = (e: RunEvent) => useGraphStore.setState(runEventPatch(useGraphStore.getState(), e));
const styled = () => {
  const s = useGraphStore.getState();
  return styleEdges(s.edges, (id) => s.nodeStates[id], new Set());
};
const isFailed = (e: ReturnType<typeof styleEdges>[number]) => e.label === "✕" && !!e.style?.strokeDasharray;

describe("route change on logreg failure and repair", () => {
  it("dashes both logreg edges with ✕, keeps the rest solid, then restores them", () => {
    useGraphStore.getState().loadRevision(revision);
    apply(event("node_state", nodes.map((n) => n.node_id), { state: "Healthy" }));

    apply(event("injection", ["logreg"], { action: "disable_node" }));
    const failed = styled();
    expect(failed.filter(isFailed).map((e) => e.id).sort()).toEqual(["a0", "b0"]);
    for (const e of failed.filter((e) => !isFailed(e))) {
      expect(e.label).toBeUndefined();
      expect(e.style?.strokeDasharray).toBeUndefined();
    }

    apply(event("node_state", ["logreg"], { state: "Healthy" }));
    for (const e of styled()) {
      expect(e.label).toBeUndefined();
      expect(e.style?.strokeDasharray).toBeUndefined();
    }
  });
});
