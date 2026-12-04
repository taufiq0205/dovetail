"use client";

import { useCallback, useMemo, useState, type DragEvent } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  Panel,
  ReactFlow,
  useReactFlow,
  type Connection,
  type Edge,
  type XYPosition,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import { useGraphStore, type GraphEdge, type GraphNode } from "@/lib/store";
import type { NodeState, PortType } from "@/lib/types";

import { contractFor, decodeDragPayload, DND_MIME, type DragPayload } from "./dnd";
import { edgeTypes, type Route } from "./flow-edge";
import { nodeTypes } from "./node-types";

export type { Route } from "./flow-edge";

export type PortCheck =
  | { ok: true }
  | { ok: false; source: PortType | null; target: PortType | null; message: string };

/** Pure port-type check used by `isValidConnection`; refusals name both port types. */
export function checkConnection(
  connection: Connection | Edge,
  nodes: readonly GraphNode[],
): PortCheck {
  const find = (nodeId: string, port: string | null | undefined, side: "inputs" | "outputs") =>
    nodes.find((n) => n.id === nodeId)?.data.contract[side].find((p) => p.name === port)?.port_type ?? null;
  const source = find(connection.source, connection.sourceHandle, "outputs");
  const target = find(connection.target, connection.targetHandle, "inputs");
  if (source && source === target) return { ok: true };
  return {
    ok: false,
    source,
    target,
    message: `Cannot connect ${source ?? "unknown port"} to ${target ?? "unknown port"}: port types differ.`,
  };
}

/** Unique, readable node id: `base`, then `base_2`, `base_3`, ... */
export function nextNodeId(base: string, nodes: readonly GraphNode[]): string {
  const taken = new Set(nodes.map((n) => n.id));
  if (!taken.has(base)) return base;
  let i = 2;
  while (taken.has(`${base}_${i}`)) i++;
  return `${base}_${i}`;
}

/** Unique id and Idle contract for a library payload; shared by drag-and-drop and the palette. */
export function buildNode(payload: DragPayload, position: XYPosition, nodes: readonly GraphNode[]): GraphNode {
  const id = nextNodeId(payload.organ?.organ_id ?? payload.kind.toLowerCase(), nodes);
  return {
    id,
    type: payload.kind,
    position,
    data: { contract: contractFor(id, payload), state: "Idle", failureReason: null, modelFamily: payload.organ?.model_family },
  };
}

const ROUTE: Partial<Record<NodeState, Route>> = { Healthy: "healthy", Degraded: "degraded", Failed: "failed" };
const FLOW_COLOR = "var(--state-healthy)";
const DEGRADED_COLOR = "var(--state-degraded)";
const FAILED_COLOR = "var(--state-failed)";
const HIGHLIGHT_COLOR = "var(--state-degraded)";
const HIGHLIGHT_NODE_CLASS = "rounded-xl outline-2 outline-offset-4 outline-[var(--state-degraded)]";

/** Run and validation styling layered on store edges; untouched edges keep their identity. */
export function styleEdges(
  edges: readonly GraphEdge[],
  stateOf: (nodeId: string) => NodeState | undefined,
  highlighted: ReadonlySet<string>,
): Edge[] {
  return edges.map((e) => {
    const source = stateOf(e.source);
    // A Failed endpoint on either side kills the route.
    const route = stateOf(e.target) === "Failed" ? "failed" : source && ROUTE[source];
    const isHighlighted = highlighted.has(e.id);
    const strokeWidth = isHighlighted ? 3 : 2;
    if (!route) {
      if (!isHighlighted) return e;
      return { ...e, style: { stroke: HIGHLIGHT_COLOR, strokeWidth } };
    }
    // FlowEdge owns the motion, so React Flow's own animation stays off.
    const routed = { ...e, type: "flow", animated: false, data: { ...e.data, route } };
    if (route === "failed") {
      return {
        ...routed,
        label: "✕",
        ariaLabel: `Failed route from ${e.source} to ${e.target}`,
        labelStyle: { fill: FAILED_COLOR, fontWeight: 700 },
        labelBgStyle: { fill: "var(--background)" },
        markerEnd: { type: MarkerType.ArrowClosed, color: FAILED_COLOR },
        style: { stroke: isHighlighted ? HIGHLIGHT_COLOR : FAILED_COLOR, strokeDasharray: "6 4", strokeWidth },
      };
    }
    if (route === "degraded") {
      return { ...routed, style: { stroke: isHighlighted ? HIGHLIGHT_COLOR : DEGRADED_COLOR, strokeDasharray: "4 4", strokeWidth } };
    }
    return { ...routed, style: { stroke: isHighlighted ? HIGHLIGHT_COLOR : FLOW_COLOR, strokeWidth } };
  });
}

/** React Flow bound to the graph store. Must render inside `ReactFlowProvider`. */
export function Canvas() {
  const nodes = useGraphStore((s) => s.nodes);
  const edges = useGraphStore((s) => s.edges);
  const highlights = useGraphStore((s) => s.highlights);
  const revision = useGraphStore((s) => s.displayedRevisionId); // keys the remount that replays node entrance (R11.5)
  const onNodesChange = useGraphStore((s) => s.onNodesChange);
  const onEdgesChange = useGraphStore((s) => s.onEdgesChange);
  const onConnect = useGraphStore((s) => s.onConnect);
  const addNode = useGraphStore((s) => s.addNode);
  const selectNode = useGraphStore((s) => s.selectNode);
  const { screenToFlowPosition } = useReactFlow();
  const [refusal, setRefusal] = useState<string | null>(null);

  const displayNodes = useMemo(() => {
    const ids = new Set(highlights.nodeIds);
    if (ids.size === 0) return nodes;
    return nodes.map((n) => (ids.has(n.id) ? { ...n, className: HIGHLIGHT_NODE_CLASS } : n));
  }, [nodes, highlights.nodeIds]);

  const displayEdges = useMemo(() => {
    const states = new Map(nodes.map((n) => [n.id, n.data.state]));
    return styleEdges(edges, (id) => states.get(id), new Set(highlights.edgeIds));
  }, [nodes, edges, highlights.edgeIds]);

  // Read nodes at call time so the callback stays stable while dragging (rerender-defer-reads).
  const isValidConnection = useCallback((c: Connection | Edge) => {
    const check = checkConnection(c, useGraphStore.getState().nodes);
    setRefusal(check.ok ? null : check.message);
    return check.ok;
  }, []);

  const onDragOver = useCallback((event: DragEvent) => {
    if (!event.dataTransfer.types.includes(DND_MIME)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  }, []);

  const onDrop = useCallback(
    (event: DragEvent) => {
      const payload = decodeDragPayload(event.dataTransfer.getData(DND_MIME));
      if (!payload) return;
      event.preventDefault();
      const position = screenToFlowPosition({ x: event.clientX, y: event.clientY });
      addNode(buildNode(payload, position, useGraphStore.getState().nodes));
    },
    [addNode, screenToFlowPosition],
  );

  return (
    <div className="size-full" onDragOver={onDragOver} onDrop={onDrop}>
      {/* shortcut: remount also refits the viewport after Submit (displayedRevisionId changes); add a load counter to the store if that annoys users. */}
      <ReactFlow<GraphNode, Edge>
        key={revision ?? "draft"}
        nodes={displayNodes}
        edges={displayEdges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        onConnectStart={() => setRefusal(null)}
        isValidConnection={isValidConnection}
        onNodeClick={(_, node) => selectNode(node.id)}
        onPaneClick={() => selectNode(null)}
        fitView
      >
        <Background variant={BackgroundVariant.Dots} gap={22} size={1} />
        <Controls />
        {refusal && (
          <Panel position="bottom-center">
            <p role="alert" className="rounded-md border border-[var(--state-failed)] bg-panel px-3 py-1.5 font-port text-xs">
              {refusal}
            </p>
          </Panel>
        )}
      </ReactFlow>
    </div>
  );
}
