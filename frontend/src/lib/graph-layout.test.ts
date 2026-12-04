import { describe, expect, it } from "vitest";

import { layoutSpec } from "./graph-spec";
import type { GraphSpec } from "./types";

const node = (node_id: string) => ({ node_id }) as GraphSpec["nodes"][number];
const edge = (a: string, b: string) =>
  ({ edge_id: `${a}-${b}`, source_node: a, source_port: "o", target_node: b, target_port: "i" }) as GraphSpec["edges"][number];

describe("layoutSpec", () => {
  const spec: GraphSpec = {
    nodes: ["data", "prep", "histgb", "randforest", "student-logreg", "combiner", "output"].map(node),
    edges: [
      edge("data", "prep"),
      ...["histgb", "randforest", "student-logreg"].flatMap((m) => [edge("prep", m), edge(m, "combiner")]),
      edge("combiner", "output"),
    ],
  };

  it("fans the models out between preprocessor and combiner", () => {
    const p = layoutSpec(spec);
    const xs = ["data", "prep", "student-logreg", "combiner", "output"].map((id) => p.get(id)!.x);
    expect(xs).toEqual([...xs].sort((a, b) => a - b));
    expect(new Set(xs).size).toBe(5);
    expect(p.get("student-logreg")!.x).toBe(p.get("histgb")!.x);
    expect(p.get("student-logreg")!.y).toBeLessThan(p.get("randforest")!.y);
    expect(p.get("randforest")!.y).toBeLessThan(p.get("histgb")!.y);
    expect(p.get("randforest")!.y).toBe(0);
  });

  it("terminates on a cycle", () => {
    expect(layoutSpec({ nodes: [node("a"), node("b")], edges: [edge("a", "b"), edge("b", "a")] }).size).toBe(2);
  });
});
