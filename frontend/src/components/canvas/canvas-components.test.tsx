import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MarkerType, ReactFlowProvider } from "@xyflow/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { useGraphStore, type GraphNode } from "@/lib/store";
import type { NodeKind, NodeState } from "@/lib/types";
import { Canvas, styleEdges } from "./canvas";
import { contractFor } from "./dnd";
import { STATE_META, StatusBadge } from "./status-badge";

// jsdom lacks the layout APIs React Flow measures nodes with.
beforeAll(() => {
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
  globalThis.DOMMatrixReadOnly ??= class {
    m22 = 1;
  } as unknown as typeof DOMMatrixReadOnly;
  // Null makes click-connect fall back to the clicked handle's DOM node.
  document.elementFromPoint ??= () => null;
});

afterEach(cleanup);

const node = (id: string, kind: NodeKind, x = 0): GraphNode => ({
  id,
  type: kind,
  position: { x, y: 0 },
  data: { contract: contractFor(id, { kind }), state: "Idle", failureReason: null },
});

const renderCanvas = () =>
  render(
    <ReactFlowProvider>
      <div style={{ width: 800, height: 600 }}>
        <Canvas />
      </div>
    </ReactFlowProvider>,
  );

const handle = (container: HTMLElement, nodeId: string, port: string, type: "source" | "target") => {
  const el = container.querySelector(`.react-flow__handle[data-nodeid="${nodeId}"][data-handleid="${port}"].${type}`);
  if (!el) throw new Error(`no ${type} handle ${nodeId}.${port}`);
  return el;
};

describe("canvas nodes", () => {
  beforeEach(() => {
    useGraphStore.setState({
      nodes: [node("src", "Data_Source"), node("prep", "Preprocessor", 300), node("out", "Output", 600)],
      edges: [],
    });
  });

  it("labels every port with its port type", () => {
    const { container } = renderCanvas();
    const prep = container.querySelector('[data-node-kind="Preprocessor"]') as HTMLElement;
    expect(within(prep).getByText("TabularFrame")).toBeInTheDocument();
    expect(within(prep).getByText("FeatureMatrix")).toBeInTheDocument();
    expect(screen.getByLabelText("Input in: TabularFrame")).toHaveAttribute("data-handleid", "in");
    expect(screen.getByLabelText("Output out: FeatureMatrix")).toHaveAttribute("data-handleid", "out");
    const out = container.querySelector('[data-node-kind="Output"]') as HTMLElement;
    expect(within(out).getByText("ClassProbabilities")).toHaveClass("font-port");
  });

  it("refuses a mismatched connection and shows both port types", () => {
    const { container } = renderCanvas();
    expect(screen.queryByRole("alert")).toBeNull();
    // Click-to-connect runs the same isValidConnection as a drag.
    act(() => void fireEvent.click(handle(container, "src", "out", "source")));
    act(() => void fireEvent.click(handle(container, "out", "in", "target")));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Cannot connect TabularFrame to ClassProbabilities: port types differ.",
    );
    expect(useGraphStore.getState().edges).toHaveLength(0);
  });

  it("accepts a matching connection without a refusal", () => {
    const { container } = renderCanvas();
    act(() => void fireEvent.click(handle(container, "src", "out", "source")));
    act(() => void fireEvent.click(handle(container, "prep", "in", "target")));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(useGraphStore.getState().edges).toMatchObject([{ source: "src", target: "prep" }]);
  });
});

describe("node state badge", () => {
  const states = Object.keys(STATE_META) as NodeState[];

  it("renders a distinct label and icon for each Node_State", () => {
    const seen = states.map((state) => {
      render(<StatusBadge state={state} />);
      const badge = screen.getByLabelText(`Status: ${state}`);
      const icon = badge.querySelector('[aria-hidden="true"]')?.textContent;
      expect(badge).toHaveTextContent(state);
      expect(icon).toBe(STATE_META[state].icon);
      cleanup();
      return icon;
    });
    expect(new Set(seen).size).toBe(states.length);
    expect(new Set(states.map((s) => STATE_META[s].className)).size).toBe(states.length);
  });

  it("shows the node's state inside the canvas node", () => {
    useGraphStore.setState({ nodes: [{ ...node("src", "Data_Source"), data: { ...node("src", "Data_Source").data, state: "Failed" } }], edges: [] });
    renderCanvas();
    expect(screen.getByLabelText("Status: Failed")).toHaveTextContent("✕Failed");
  });
});

describe("failed-route edges", () => {
  // jsdom has no handle geometry, so React Flow never draws edges; assert the props it receives.
  it("styles edges leaving a Failed node dashed with an arrow marker and ✕ label (R18.3, R18.5)", () => {
    const edges = [
      { id: "e1", source: "a", target: "b" },
      { id: "e2", source: "b", target: "c" },
    ];
    const [failed, healthy] = styleEdges(edges, (id) => (id === "a" ? "Failed" : "Healthy"), new Set());
    expect(failed.style?.strokeDasharray).toBeTruthy();
    expect(failed.markerEnd).toMatchObject({ type: MarkerType.ArrowClosed });
    expect(failed.label).toBe("✕");
    expect(failed.animated).toBe(false);
    expect(healthy.style?.strokeDasharray).toBeUndefined();
    expect(healthy.markerEnd).toBeUndefined();
  });
});
