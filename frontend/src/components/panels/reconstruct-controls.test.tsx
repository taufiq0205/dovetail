import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import type { NodeContract, OrganMetadata, ReconstructionOutcome } from "@/lib/types";
import { ReconstructControls } from "./reconstruct-controls";

vi.mock("@/lib/api", () => ({
  reconstruct: vi.fn(),
  activateReconstruction: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const contract: NodeContract = {
  node_id: "n1",
  kind: "Organ_Node",
  inputs: [],
  outputs: [],
  organ_id: "lr",
  organ_version: 1,
};
const organ = (availability: OrganMetadata["availability"]): OrganMetadata => ({
  organ_id: "lr",
  version: 1,
  model_family: "lr",
  feature_schema: ["a"],
  class_ordering: ["x", "y"],
  artifact_location: "",
  availability,
});
const outcome = (o: Partial<ReconstructionOutcome>): ReconstructionOutcome => ({
  reconstruction_id: "rec-1",
  eligible: true,
  agreement: 0.9,
  majority_agreement: 0.4,
  organ_id: "student",
  organ_version: 2,
  train_records: 80,
  holdout_records: 20,
  distillation: "soft",
  ...o,
});
const reconstructBtn = () => screen.getByRole("button", { name: "Reconstruct" });

describe("ReconstructControls", () => {
  it("disables Reconstruct while the artifact is available (R14.6)", () => {
    render(<ReconstructControls contract={contract} organ={organ("available")} />);
    expect(reconstructBtn()).toBeDisabled();
    expect(screen.getByText(/Available when the organ artifact is unavailable/)).toBeInTheDocument();
  });

  it("enables Reconstruct when the artifact is unavailable", () => {
    render(<ReconstructControls contract={contract} organ={organ("unavailable")} />);
    expect(reconstructBtn()).toBeEnabled();
  });

  it("shows an eligible student and enables Activate (R14.6)", async () => {
    vi.mocked(api.reconstruct).mockResolvedValue({ ok: true, outcome: outcome({}) });
    vi.mocked(api.activateReconstruction).mockResolvedValue({
      activated: true,
      revision_id: "r",
      organ_id: "student",
      organ_version: 2,
    });
    render(<ReconstructControls contract={contract} organ={organ("unavailable")} />);
    fireEvent.click(reconstructBtn());
    expect(await screen.findByText("Eligible")).toBeInTheDocument();
    expect(screen.getByText(/Agreement 0\.900 vs Majority_Prediction_Agreement 0\.400/)).toBeInTheDocument();
    const activate = screen.getByRole("button", { name: "Activate student" });
    expect(activate).toBeEnabled();
    fireEvent.click(activate);
    await waitFor(() => expect(api.activateReconstruction).toHaveBeenCalledWith("rec-1"));
    expect(await screen.findByRole("status")).toHaveTextContent("Student activated");
  });

  it("keeps Activate disabled for a rejected student", async () => {
    vi.mocked(api.reconstruct).mockResolvedValue({ ok: true, outcome: outcome({ eligible: false, agreement: 0.3 }) });
    render(<ReconstructControls contract={contract} organ={organ("unavailable")} />);
    fireEvent.click(reconstructBtn());
    expect(await screen.findByText("Rejected")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Activate student" })).toBeDisabled();
  });

  it("shows the history shortfall as N of M required", async () => {
    vi.mocked(api.reconstruct).mockResolvedValue({
      ok: false,
      shortfall: { detail: "Not enough history records.", available: 12, required: 50 },
    });
    render(<ReconstructControls contract={contract} organ={organ("unavailable")} />);
    fireEvent.click(reconstructBtn());
    expect(await screen.findByText("History records: 12 of 50 required")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Not enough history records.");
    expect(screen.queryByRole("button", { name: "Activate student" })).not.toBeInTheDocument();
  });
});
