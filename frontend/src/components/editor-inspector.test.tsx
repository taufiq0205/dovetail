import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useGraphStore } from "@/lib/store";
import type { NodeContract } from "@/lib/types";
import { EditorInspector } from "./editor";

vi.mock("@/lib/api", () => ({
  ApiError: class extends Error {},
  disableNode: vi.fn(),
  makeArtifactUnavailable: vi.fn(),
  restoreFailure: vi.fn(),
  trainCandidate: vi.fn(),
  transplant: vi.fn(),
  reconstruct: vi.fn(),
  activateReconstruction: vi.fn(),
  getComparison: vi.fn(() => Promise.resolve(null)),
}));

const initial = useGraphStore.getState();
beforeEach(() => useGraphStore.setState(initial, true));
afterEach(cleanup);

const organ: NodeContract = {
  node_id: "organ-1", kind: "Organ_Node", inputs: [], outputs: [], organ_id: "lr", organ_version: 1,
};
const source: NodeContract = { node_id: "src", kind: "Data_Source_Node", inputs: [], outputs: [] };

const load = (...contracts: NodeContract[]) =>
  useGraphStore.getState().loadRevision({ revision_id: "r1", spec: { nodes: contracts, edges: [] } });
const renderInspector = () => render(<EditorInspector organs={[]} onTrained={() => {}} />);

describe("EditorInspector card", () => {
  it("renders nothing with no selection (R6.1)", () => {
    load(organ);
    const { container } = renderInspector();
    expect(container).toBeEmptyDOMElement();
  });

  it("renders the card and Inspector after selectNode (R6.2)", () => {
    load(organ);
    useGraphStore.getState().selectNode("organ-1");
    renderInspector();
    expect(screen.getByLabelText("Inspector")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "organ-1" })).toBeInTheDocument();
  });

  it("shows Failure, Transplant and Reconstruct controls for Organ_Nodes only (R6.3, 9.5)", () => {
    load(organ, source);
    useGraphStore.getState().selectNode("organ-1");
    renderInspector();
    expect(screen.getByRole("button", { name: "Disable node" })).toBeInTheDocument();
    expect(screen.getByLabelText("Transplant")).toBeInTheDocument();
    expect(screen.getByLabelText("Reconstruction")).toBeInTheDocument();

    cleanup();
    useGraphStore.getState().selectNode("src");
    renderInspector();
    expect(screen.queryByLabelText("Transplant")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Reconstruction")).not.toBeInTheDocument();
  });

  it("clears selectedNodeId from the close button (R6.4)", () => {
    load(organ);
    useGraphStore.getState().selectNode("organ-1");
    renderInspector();
    fireEvent.click(screen.getByRole("button", { name: "Close inspector" }));
    expect(useGraphStore.getState().selectedNodeId).toBeNull();
  });

  it("scrolls long content inside the card (R6.5, 12.5)", () => {
    load(organ);
    useGraphStore.getState().selectNode("organ-1");
    renderInspector();
    expect(screen.getByLabelText("Inspector")).toHaveClass("overflow-y-auto");
  });
});
