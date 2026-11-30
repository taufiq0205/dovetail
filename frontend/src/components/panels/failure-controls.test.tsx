import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import type { NodeContract } from "@/lib/types";
import { FailureControls } from "./failure-controls";

vi.mock("@/lib/api", () => ({
  disableNode: vi.fn(),
  makeArtifactUnavailable: vi.fn(),
  restoreFailure: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const contract = (extra: Partial<NodeContract> = {}): NodeContract => ({
  node_id: "n1",
  kind: "Organ_Node",
  inputs: [{ name: "in", port_type: "FeatureMatrix" }],
  outputs: [{ name: "out", port_type: "ClassProbabilities" }],
  organ_id: "lr",
  organ_version: 2,
  ...extra,
});

describe("FailureControls", () => {
  it("calls the disable, unavailable and restore routes with the node's ids (R8.5)", async () => {
    render(<FailureControls contract={contract()} />);

    fireEvent.click(screen.getByRole("button", { name: "Disable node" }));
    await waitFor(() => expect(api.disableNode).toHaveBeenCalledWith("n1"));

    fireEvent.click(screen.getByRole("button", { name: "Make artifact unavailable" }));
    await waitFor(() => expect(api.makeArtifactUnavailable).toHaveBeenCalledWith("lr", 2, "n1"));

    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    await waitFor(() =>
      expect(api.restoreFailure).toHaveBeenCalledWith({ node_id: "n1", organ_id: "lr", version: 2 }),
    );
  });

  it("disables artifact controls and restores by node only when no organ is assigned", async () => {
    render(<FailureControls contract={contract({ organ_id: undefined, organ_version: undefined })} />);
    expect(screen.getByRole("button", { name: "Make artifact unavailable" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(api.restoreFailure).toHaveBeenCalledWith({ node_id: "n1" }));
  });

  it("shows the API error", async () => {
    vi.mocked(api.disableNode).mockRejectedValueOnce(new Error("boom"));
    render(<FailureControls contract={contract()} />);
    fireEvent.click(screen.getByRole("button", { name: "Disable node" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });
});
