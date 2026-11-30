import type { GraphEdge, GraphNode, ValidationHighlights } from "./store";
import type { GraphSpec, SchemaViolation, ValidationError } from "./types";

const COLUMN_WIDTH = 240;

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
  return {
    nodes: spec.nodes.map((contract, i) => ({
      id: contract.node_id,
      type: contract.kind,
      position: { x: i * COLUMN_WIDTH, y: 0 },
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
