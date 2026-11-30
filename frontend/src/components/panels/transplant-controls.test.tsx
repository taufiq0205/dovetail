import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import type { NodeContract, OrganMetadata } from "@/lib/types";
import { TransplantControls, reorderMapping } from "./transplant-controls";

vi.mock("@/lib/api", () => ({
  trainCandidate: vi.fn(),
  transplant: vi.fn(),
  ApiError: class extends Error {},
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
const organ = (o: Partial<OrganMetadata>): OrganMetadata => ({
  organ_id: "cand",
  version: 1,
  model_family: "rf",
  feature_schema: ["a", "b"],
  class_ordering: ["x", "y"],
  artifact_location: "",
  availability: "available",
  ...o,
});
const report = {
  compatible: true,
  missing_features: [],
  mismatched_classes: [],
  port_types_match: true,
  feature_order_differs: true,
  class_order_differs: false,
};

describe("TransplantControls", () => {
  it("maps reordered positions", () => {
    expect(reorderMapping(["a", "b"], ["b", "a"])).toEqual([
      { name: "a", to: 0, from: 1 },
      { name: "b", to: 1, from: 0 },
    ]);
  });

  it("shows mapping, then score vs threshold after Start transplant (R12.4, R12.6)", async () => {
    vi.mocked(api.transplant).mockImplementation((async (_r: unknown, mode: string) =>
      mode === "check"
        ? { ok: true, result: report }
        : {
            ok: true,
            result: { activated: true, score: 0.9, threshold: 0.8, revision_id: "r2", organ_id: null, organ_version: null, validation_errors: [] },
          }) as never);
    render(
      <TransplantControls
        contract={contract}
        target={organ({ organ_id: "lr", feature_schema: ["a", "b"] })}
        candidate={organ({ feature_schema: ["b", "a"] })}
        onTrained={vi.fn()}
      />,
    );
    await screen.findByRole("list", { name: "Feature reordering" });
    fireEvent.click(screen.getByRole("button", { name: "Start transplant" }));
    await screen.findByText(/score 0.900 vs threshold 0.800/);
    expect(api.transplant).toHaveBeenLastCalledWith({ organ_id: "cand", version: 1, node_id: "n1" }, "activate");
  });

  it("lists missing features and mismatched classes on 422", async () => {
    vi.mocked(api.transplant).mockResolvedValue({
      ok: false,
      incompatible: { detail: "Incompatible candidate", missing_features: ["f1"], mismatched_classes: ["c1"] },
    } as never);
    render(<TransplantControls contract={contract} candidate={organ({})} onTrained={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Missing features: f1")).toBeTruthy());
    expect(screen.getByText("Mismatched classes: c1")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Start transplant" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
