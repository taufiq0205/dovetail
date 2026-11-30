import type { NodeContract, NodeKind, OrganMetadata, PortType } from "@/lib/types";

/** Drag data format between the Organ_Library and the Canvas. */
export const DND_MIME = "application/dovetail-node";

export type DragPayload = { kind: NodeKind; organ?: OrganMetadata };

export const encodeDragPayload = (payload: DragPayload): string => JSON.stringify(payload);

const KINDS: readonly NodeKind[] = ["Data_Source", "Preprocessor", "Organ_Node", "Combiner", "Output"];

/** Parse drag data from an untrusted source; null when it is not a Dovetail payload. */
export function decodeDragPayload(raw: string): DragPayload | null {
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null) return null;
    const { kind, organ } = value as Partial<DragPayload>;
    if (!kind || !KINDS.includes(kind)) return null;
    if (kind === "Organ_Node" && (typeof organ?.organ_id !== "string" || typeof organ.version !== "number")) {
      return null;
    }
    return kind === "Organ_Node" ? { kind, organ } : { kind };
  } catch {
    return null;
  }
}

// shortcut: fixed 3 Combiner inputs (one per scenario organ), make it configurable if organ count varies.
export const COMBINER_INPUTS = 3;

type PortSpec = [name: string, type: PortType][];
// Port names and types follow the backend's valid graph shape (backend/tests/strategies.py).
const PORTS: Record<NodeKind, { inputs: PortSpec; outputs: PortSpec }> = {
  Data_Source: { inputs: [], outputs: [["out", "TabularFrame"]] },
  Preprocessor: { inputs: [["in", "TabularFrame"]], outputs: [["out", "FeatureMatrix"]] },
  Organ_Node: { inputs: [["in", "FeatureMatrix"]], outputs: [["out", "ClassProbabilities"]] },
  Combiner: {
    inputs: Array.from({ length: COMBINER_INPUTS }, (_, i) => [`in_${i}`, "ClassProbabilities"]),
    outputs: [["out", "ClassProbabilities"]],
  },
  Output: { inputs: [["in", "ClassProbabilities"]], outputs: [] },
};

const toPorts = (spec: PortSpec) => spec.map(([name, port_type]) => ({ name, port_type }));

/** The Node_Contract a dropped payload becomes. */
export function contractFor(nodeId: string, { kind, organ }: DragPayload): NodeContract {
  const { inputs, outputs } = PORTS[kind];
  return {
    node_id: nodeId,
    kind,
    inputs: toPorts(inputs),
    outputs: toPorts(outputs),
    ...(kind === "Organ_Node" && organ ? { organ_id: organ.organ_id, organ_version: organ.version } : {}),
  };
}
