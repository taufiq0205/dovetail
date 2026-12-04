import type { GraphEdge, GraphNode, ValidationHighlights } from "./store";
import type { GraphSpec, SchemaViolation, ValidationError } from "./types";

const COLUMN_WIDTH = 300;
const ROW_HEIGHT = 140;

/**
 * Left-to-right layers (longest path from a source) with parallel nodes stacked and centred on y=0.
 * Within a layer, ids sort descending so the demo reads student/logreg, randforest, histgb top to bottom.
 */
export function layoutSpec(spec: GraphSpec): Map<string, { x: number; y: number }> {
  const layer = new Map(spec.nodes.map((n) => [n.node_id, 0]));
  // n passes settle any DAG; the cap also stops a cyclic spec from looping forever.
  for (let pass = 0; pass < spec.nodes.length; pass++) {
    for (const e of spec.edges) {
      const next = (layer.get(e.source_node) ?? 0) + 1;
      if (layer.has(e.target_node) && next > layer.get(e.target_node)!) layer.set(e.target_node, next);
    }
  }
  const columns = new Map<number, string[]>();
  for (const [id, l] of layer) columns.set(l, [...(columns.get(l) ?? []), id]);
  const positions = new Map<string, { x: number; y: number }>();
  for (const [l, ids] of columns) {
    ids.sort().reverse().forEach((id, row) =>
      positions.set(id, { x: l * COLUMN_WIDTH, y: (row - (ids.length - 1) / 2) * ROW_HEIGHT }),
    );
  }
  return positions;
}

/** Canvas -> Graph_Spec. Handles carry port names; node id is the contract's node_id. */
export function toGraphSpec(nodes: GraphNode[], edges: GraphEdge[]): GraphSpec {
  return {
    nodes: nodes.map((n) => ({ ...n.data.contract, node_id: n.id })),
    edges: edges.map((e) => ({
      edge_id: e.id,
      source_node: e.source,
      // A handle-less edge gets an empty port so the Graph_Validator reports it.
      source_port: e.sourceHandle ?? "",
      target_node: e.target,
      target_port: e.targetHandle ?? "",
    })),
  };
}

/** Graph_Spec -> canvas, mirroring store.loadRevision (which also keeps prior positions and states). */
export function fromGraphSpec(spec: GraphSpec): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const positions = layoutSpec(spec);
  return {
    nodes: spec.nodes.map((contract) => ({
      id: contract.node_id,
      type: contract.kind,
      position: positions.get(contract.node_id)!,
      data: { contract, state: "Idle", failureReason: null },
    })),
    edges: spec.edges.map((e) => ({
      id: e.edge_id,
      source: e.source_node,
      sourceHandle: e.source_port,
      target: e.target_node,
      targetHandle: e.target_port,
    })),
  };
}

export const isValidationError = (e: ValidationError | SchemaViolation): e is ValidationError =>
  "code" in e;

/** Node and edge ids referenced by validation errors; schema violations reference none. */
export function highlightsFrom(errors: (ValidationError | SchemaViolation)[]): ValidationHighlights {
  const nodeIds = new Set<string>();
  const edgeIds = new Set<string>();
  for (const e of errors.filter(isValidationError)) {
    e.node_ids.forEach((id) => nodeIds.add(id));
    if (e.edge_id) edgeIds.add(e.edge_id);
  }
  return { nodeIds: [...nodeIds], edgeIds: [...edgeIds] };
}
