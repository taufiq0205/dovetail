import { describe, expect, it } from "vitest";

import type { GraphEdge, GraphNode } from "@/lib/store";
import type { NodeKind, NodeState } from "@/lib/types";

import { checkConnection, nextNodeId, styleEdges } from "./canvas";
import { contractFor, decodeDragPayload, encodeDragPayload } from "./dnd";

const node = (id: string, kind: NodeKind): GraphNode => ({
  id,
  type: kind,
  position: { x: 0, y: 0 },
  data: { contract: contractFor(id, { kind }), state: "Idle", failureReason: null },
});

describe("canvas helpers", () => {
  it("refuses mismatched port types and names both", () => {
    const nodes = [node("src", "Data_Source"), node("prep", "Preprocessor"), node("out", "Output")];
    expect(checkConnection({ source: "src", sourceHandle: "out", target: "prep", targetHandle: "in" }, nodes)).toEqual({ ok: true });
    const refused = checkConnection({ source: "src", sourceHandle: "out", target: "out", targetHandle: "in" }, nodes);
    expect(refused).toMatchObject({ ok: false, source: "TabularFrame", target: "ClassProbabilities" });
    expect(!refused.ok && refused.message).toMatch(/TabularFrame.*ClassProbabilities/);
  });

  it("styles flowed, failed, and highlighted edges", () => {
    const edges: GraphEdge[] = [
      { id: "a", source: "ok", target: "x" },
      { id: "b", source: "dead", target: "x" },
      { id: "c", source: "idle", target: "x" },
      { id: "d", source: "idle", target: "x" },
    ];
    const states: Record<string, NodeState> = { ok: "Healthy", dead: "Failed", idle: "Idle" };
    const [a, b, c, d] = styleEdges(edges, (id) => states[id], new Set(["d"]));
    expect(a.data?.route).toBe("healthy");
    expect(b).toMatchObject({ animated: false, label: "✕", style: { strokeDasharray: "6 4" } });
    expect(c).toBe(edges[2]);
    expect(d.style?.strokeWidth).toBe(3);
  });

  it("styles an edge failed when its target is Failed", () => {
    const edges: GraphEdge[] = [
      { id: "a", source: "ok", target: "dead" },
      { id: "b", source: "ok", target: "ok2" },
    ];
    const states: Record<string, NodeState> = { ok: "Healthy", ok2: "Healthy", dead: "Failed" };
    const [a, b] = styleEdges(edges, (id) => states[id], new Set());
    expect(a).toMatchObject({ label: "✕", style: { strokeDasharray: "6 4" } });
    expect(b.label).toBeUndefined();
    expect(b.style?.strokeDasharray).toBeUndefined();
  });

  it("round-trips drag payloads and rejects foreign data", () => {
    const organ = {
      organ_id: "lr", version: 2, model_family: "logreg", feature_schema: [], class_ordering: [],
      artifact_location: "", availability: "available" as const,
    };
    expect(decodeDragPayload(encodeDragPayload({ kind: "Organ_Node", organ }))).toEqual({ kind: "Organ_Node", organ });
    expect(decodeDragPayload("{\"kind\":\"Nope\"}")).toBeNull();
    expect(decodeDragPayload("{\"kind\":\"Organ_Node\"}")).toBeNull();
    expect(decodeDragPayload("not json")).toBeNull();
    expect(contractFor("lr", { kind: "Organ_Node", organ })).toMatchObject({ organ_id: "lr", organ_version: 2 });
  });

  it("generates unique node ids", () => {
    expect(nextNodeId("lr", [node("lr", "Organ_Node"), node("lr_2", "Organ_Node")])).toBe("lr_3");
  });
});
