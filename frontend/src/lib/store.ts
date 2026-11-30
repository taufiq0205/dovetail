import type { Edge, Node, OnEdgesChange, OnNodesChange } from "@xyflow/react";
import { create } from "zustand";

import type {
  Comparison,
  GraphRevision,
  NodeContract,
  NodeState,
  RunEvent,
  VitalSigns,
} from "./types";

export type GraphNodeData = {
  contract: NodeContract;
  state: NodeState;
  failureReason: string | null;
};
export type GraphNode = Node<GraphNodeData, NodeContract["kind"]>;
export type GraphEdge = Edge;

export type ConnectionStatus = "connecting" | "open" | "closed";

export interface ValidationHighlights {
  nodeIds: string[];
  edgeIds: string[];
}

interface GraphStore {
  nodes: GraphNode[];
  edges: GraphEdge[];
  displayedRevisionId: string | null;
  activeRevisionId: string | null;
  lastWorkingRevisionId: string | null;
  nodeStates: Record<string, NodeState>;
  failureReasons: Record<string, string>;
  vitalSigns: VitalSigns | null;
  comparison: Comparison | null;
  events: RunEvent[];
  connection: ConnectionStatus;
  highlights: ValidationHighlights;
  selectedNodeId: string | null;

  onNodesChange: OnNodesChange<GraphNode>;
  onEdgesChange: OnEdgesChange<GraphEdge>;
  setGraph: (nodes: GraphNode[], edges: GraphEdge[]) => void;
  loadRevision: (revision: GraphRevision) => void;
  setNodeState: (nodeId: string, state: NodeState, reason?: string | null) => void;
  setRevisionIds: (ids: {
    active?: string | null;
    lastWorking?: string | null;
  }) => void;
  setVitalSigns: (vitals: VitalSigns | null) => void;
  setComparison: (comparison: Comparison | null) => void;
  appendEvent: (event: RunEvent) => void;
  setConnection: (status: ConnectionStatus) => void;
  setHighlights: (highlights: ValidationHighlights) => void;
  selectNode: (nodeId: string | null) => void;
}

const COLUMN_WIDTH = 240;

export const useGraphStore = create<GraphStore>()((set) => ({
  nodes: [],
  edges: [],
  displayedRevisionId: null,
  activeRevisionId: null,
  lastWorkingRevisionId: null,
  nodeStates: {},
  failureReasons: {},
  vitalSigns: null,
  comparison: null,
  events: [],
  connection: "connecting",
  highlights: { nodeIds: [], edgeIds: [] },
  selectedNodeId: null,

  // @xyflow/react v13 dropped applyNodeChanges/applyEdgeChanges; changesets apply themselves.
  onNodesChange: (changes) => set((s) => ({ nodes: changes.applyTo(s.nodes) })),
  onEdgesChange: (changes) => set((s) => ({ edges: changes.applyTo(s.edges) })),
  setGraph: (nodes, edges) => set({ nodes, edges }),

  // Replace the canvas with a stored revision, keeping positions of nodes that survive.
  loadRevision: ({ revision_id, spec }) =>
    set((s) => {
      const positions = new Map(s.nodes.map((n) => [n.id, n.position]));
      return {
        displayedRevisionId: revision_id,
        highlights: { nodeIds: [], edgeIds: [] },
        nodes: spec.nodes.map((contract, i) => ({
          id: contract.node_id,
          type: contract.kind,
          position: positions.get(contract.node_id) ?? { x: i * COLUMN_WIDTH, y: 0 },
          data: {
            contract,
            state: s.nodeStates[contract.node_id] ?? "Idle",
            failureReason: s.failureReasons[contract.node_id] ?? null,
          },
        })),
        edges: spec.edges.map((e) => ({
          id: e.edge_id,
          source: e.source_node,
          sourceHandle: e.source_port,
          target: e.target_node,
          targetHandle: e.target_port,
        })),
      };
    }),

  // New node object (and new data) so React Flow and memoized nodes see the change.
  setNodeState: (nodeId, state, reason = null) =>
    set((s) => {
      const failureReasons = { ...s.failureReasons };
      if (reason) failureReasons[nodeId] = reason;
      else delete failureReasons[nodeId];
      return {
        nodeStates: { ...s.nodeStates, [nodeId]: state },
        failureReasons,
        nodes: s.nodes.map((n) =>
          n.id === nodeId
            ? { ...n, data: { ...n.data, state, failureReason: reason } }
            : n,
        ),
      };
    }),

  setRevisionIds: ({ active, lastWorking }) =>
    set((s) => ({
      activeRevisionId: active === undefined ? s.activeRevisionId : active,
      lastWorkingRevisionId:
        lastWorking === undefined ? s.lastWorkingRevisionId : lastWorking,
    })),
  setVitalSigns: (vitalSigns) => set({ vitalSigns }),
  setComparison: (comparison) => set({ comparison }),
  appendEvent: (event) => set((s) => ({ events: [...s.events, event] })),
  setConnection: (connection) => set({ connection }),
  setHighlights: (highlights) => set({ highlights }),
  selectNode: (selectedNodeId) => set({ selectedNodeId }),
}));
