import { describe, expect, it } from "vitest";
import { fromGraphSpec, highlightsFrom, toGraphSpec } from "./graph-spec";
import type { GraphSpec } from "./types";

const spec: GraphSpec = {
  nodes: [
    { node_id: "src", kind: "Data_Source", inputs: [], outputs: [{ name: "rows", port_type: "TabularFrame" }] },
    {
      node_id: "org",
      kind: "Organ_Node",
      inputs: [{ name: "features", port_type: "FeatureMatrix" }],
      outputs: [{ name: "probs", port_type: "ClassProbabilities" }],
      organ_id: "lr",
      organ_version: 1,
    },
  ],
  edges: [{ edge_id: "e1", source_node: "src", source_port: "rows", target_node: "org", target_port: "features" }],
};

describe("graph-spec", () => {
  it("round-trips Graph_Spec through React Flow nodes and edges", () => {
    const { nodes, edges } = fromGraphSpec(spec);
    expect(toGraphSpec(nodes, edges)).toEqual(spec);
  });

  it("gives handle-less edges empty ports", () => {
    const { nodes } = fromGraphSpec(spec);
    const out = toGraphSpec(nodes, [{ id: "e2", source: "src", target: "org" }]);
    expect(out.edges[0]).toMatchObject({ source_port: "", target_port: "" });
  });

  it("collects highlights from validation errors and ignores schema violations", () => {
    expect(
      highlightsFrom([
        { code: "type_mismatch", node_ids: ["a", "b"], edge_id: "e1", detail: "" },
        { code: "cycle", node_ids: ["b", "c"], edge_id: null, detail: "" },
        { path: "nodes.0.kind", message: "bad" },
      ]),
    ).toEqual({ nodeIds: ["a", "b", "c"], edgeIds: ["e1"] });
  });
});
