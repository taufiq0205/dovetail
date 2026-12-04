import {
  addEdge,
  type Edge,
  type Node,
  type OnConnect,
  type OnEdgesChange,
  type OnNodesChange,
} from "@xyflow/react";
import { create } from "zustand";
import { layoutSpec } from "./graph-spec";

import type {
  Comparison,
  Examples,
  GraphRevision,
  NodeContract,
  NodeState,
  RunEvent,
  VitalSigns,
} from "./types";

/** Single source for canvas node data: the store writes it, node components render it. */
export type GraphNodeData = {
  contract: NodeContract;
  state: NodeState;
  failureReason: string | null;
  /** Organ_Node only: model family from the Organ_Registry. */
  modelFamily?: string;
  /** Combiner only: upstream inputs that delivered output in the latest run. */
  liveInputs?: number;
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
  demoCompleted: string[];
  /** First-run guide hidden by the user; kept in memory only. */
  guideDismissed: boolean;
  /** Presenter mode (keyboard shortcuts + notes strip); in memory only, kept across resetSession. */
  presenterMode: boolean;
  examples: Examples | null;
  events: RunEvent[];
  connection: ConnectionStatus;
  highlights: ValidationHighlights;
  selectedNodeId: string | null;

  onNodesChange: OnNodesChange<GraphNode>;
  onEdgesChange: OnEdgesChange<GraphEdge>;
  onConnect: OnConnect;
  addNode: (node: GraphNode) => void;
  setGraph: (nodes: GraphNode[], edges: GraphEdge[]) => void;
  loadRevision: (revision: GraphRevision) => void;
  setNodeState: (nodeId: string, state: NodeState, reason?: string | null) => void;
  setRevisionIds: (ids: {
    active?: string | null;
    lastWorking?: string | null;
  }) => void;
  setVitalSigns: (vitals: VitalSigns | null) => void;
  setComparison: (comparison: Comparison | null) => void;
  setDemoCompleted: (steps: string[]) => void;
  setGuideDismissed: (dismissed: boolean) => void;
  setPresenterMode: (on: boolean) => void;
  setExamples: (examples: Examples | null) => void;
  appendEvent: (event: RunEvent) => void;
  /** Apply one Event_Stream event: log it and update states, ids and vitals it carries. */
  applyRunEvent: (event: RunEvent) => void;
  setConnection: (status: ConnectionStatus) => void;
  setHighlights: (highlights: ValidationHighlights) => void;
  selectNode: (nodeId: string | null) => void;
  /** Back to the empty start state after the backend wiped everything (dataset swap). */
  resetSession: () => void;
}

const NODE_STATES: readonly NodeState[] = ["Idle", "Running", "Healthy", "Degraded", "Failed", "Recovering"];
const isNodeState = (v: unknown): v is NodeState => NODE_STATES.includes(v as NodeState);
const str = (v: unknown) => (typeof v === "string" && v ? v : null);

// New node object (and new data) for each touched node so React Flow and memoized nodes see the change.
function patchStates(s: GraphStore, nodeIds: readonly string[], state: NodeState, reason: string | null) {
  const ids = new Set(nodeIds);
  const nodeStates = { ...s.nodeStates };
  const failureReasons = { ...s.failureReasons };
  for (const id of ids) {
    nodeStates[id] = state;
    if (reason) failureReasons[id] = reason;
    else delete failureReasons[id];
  }
  return {
    nodeStates,
    failureReasons,
    nodes: s.nodes.map((n) =>
      ids.has(n.id) ? { ...n, data: { ...n.data, state, failureReason: reason } } : n,
    ),
  };
}

export function runEventPatch(s: GraphStore, e: RunEvent): Partial<GraphStore> {
  const p = e.payload ?? {};
  // R16.2: every event carries the Active_Revision id.
  const patch: Partial<GraphStore> = { events: [...s.events, e] };
  // demo_check_failed may carry an empty revision id; do not clear the Active_Revision with it.
  if (e.revision_id) patch.activeRevisionId = e.revision_id;
  const lastWorking = str(p.last_working_revision_id);
  if (lastWorking) patch.lastWorkingRevisionId = lastWorking;
  if (p.vital_signs && typeof p.vital_signs === "object") patch.vitalSigns = p.vital_signs as VitalSigns;
  if (e.event_type === "run_started") {
    // A new run: every node starts Idle so the "data flowed" edge style restarts from nothing.
    return {
      ...patch,
      nodeStates: {},
      failureReasons: {},
      nodes: s.nodes.map((n) => ({ ...n, data: { ...n.data, state: "Idle", failureReason: null, liveInputs: undefined } })),
    };
  }
  if (e.event_type === "injection" && p.action === "disable_node" && e.node_ids.length > 0) {
    // The failure step shows the dead node now; HealthMonitor only reports Failed on the next run.
    return { ...patch, ...patchStates(s, e.node_ids, "Failed", "disabled") };
  }
  if (e.event_type === "health" && p.kind === "fallback") {
    // R9.3: the Combiner averaged only the surviving organs, so "k of n in" is their count.
    const surviving = Array.isArray(p.surviving_node_ids) ? p.surviving_node_ids.length : null;
    if (surviving === null) return patch;
    return {
      ...patch,
      nodes: s.nodes.map((n) =>
        n.data.contract.kind === "Combiner" ? { ...n, data: { ...n.data, liveInputs: surviving } } : n,
      ),
    };
  }
  if (e.event_type === "health" && str(p.reason) && e.node_ids.length > 0) {
    // Failure reason only; the Failed state itself arrives in the node_state event.
    const reason = str(p.reason);
    const ids = new Set(e.node_ids);
    const failureReasons = { ...s.failureReasons };
    for (const id of ids) failureReasons[id] = reason!;
    return {
      ...patch,
      failureReasons,
      nodes: s.nodes.map((n) => (ids.has(n.id) ? { ...n, data: { ...n.data, failureReason: reason } } : n)),
    };
  }
  if (isNodeState(p.state) && e.node_ids.length > 0) {
    const reason = str(p.reason) ?? str(p.failure_reason);
    return { ...patch, ...patchStates(s, e.node_ids, p.state, reason) };
  }
  return patch;
}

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
  demoCompleted: [],
  guideDismissed: false,
  presenterMode: false,
  examples: null,
  events: [],
  connection: "connecting",
  highlights: { nodeIds: [], edgeIds: [] },
  selectedNodeId: null,

  // @xyflow/react v13 dropped applyNodeChanges/applyEdgeChanges; changesets apply themselves.
  onNodesChange: (changes) => set((s) => ({ nodes: changes.applyTo(s.nodes) })),
  onEdgesChange: (changes) => set((s) => ({ edges: changes.applyTo(s.edges) })),
  onConnect: (connection) => set((s) => ({ edges: addEdge(connection, s.edges) })),
  addNode: (node) => set((s) => ({ nodes: [...s.nodes, node] })),
  setGraph: (nodes, edges) => set({ nodes, edges }),

  // Replace the canvas with a stored revision, keeping positions of nodes that survive.
  loadRevision: ({ revision_id, spec }) =>
    set((s) => {
      const previous = new Map(s.nodes.map((n) => [n.id, n]));
      const layout = layoutSpec(spec);
      return {
        displayedRevisionId: revision_id,
        highlights: { nodeIds: [], edgeIds: [] },
        nodes: spec.nodes.map((contract) => ({
          id: contract.node_id,
          type: contract.kind,
          position: previous.get(contract.node_id)?.position ?? layout.get(contract.node_id)!,
          data: {
            contract,
            modelFamily: previous.get(contract.node_id)?.data.modelFamily,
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

  setNodeState: (nodeId, state, reason = null) => set((s) => patchStates(s, [nodeId], state, reason)),

  setRevisionIds: ({ active, lastWorking }) =>
    set((s) => ({
      activeRevisionId: active === undefined ? s.activeRevisionId : active,
      lastWorkingRevisionId:
        lastWorking === undefined ? s.lastWorkingRevisionId : lastWorking,
    })),
  setVitalSigns: (vitalSigns) => set({ vitalSigns }),
  setComparison: (comparison) => set({ comparison }),
  setDemoCompleted: (demoCompleted) => set({ demoCompleted }),
  setGuideDismissed: (guideDismissed) => set({ guideDismissed }),
  setPresenterMode: (presenterMode) => set({ presenterMode }),
  setExamples: (examples) => set({ examples }),
  appendEvent: (event) => set((s) => ({ events: [...s.events, event] })),
  applyRunEvent: (event) => set((s) => runEventPatch(s, event)),
  setConnection: (connection) => set({ connection }),
  setHighlights: (highlights) => set({ highlights }),
  selectNode: (selectedNodeId) => set({ selectedNodeId }),
  resetSession: () =>
    set({
      nodes: [],
      edges: [],
      displayedRevisionId: null,
      activeRevisionId: null,
      lastWorkingRevisionId: null,
      nodeStates: {},
      failureReasons: {},
      vitalSigns: null,
      comparison: null,
      demoCompleted: [],
      guideDismissed: false,
      examples: null,
      events: [],
      highlights: { nodeIds: [], edgeIds: [] },
      selectedNodeId: null,
    }),
}));
