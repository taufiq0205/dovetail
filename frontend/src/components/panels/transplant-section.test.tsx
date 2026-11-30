import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StatusBadge } from "@/components/canvas/status-badge";
import * as api from "@/lib/api";
import type { NodeContract, OrganMetadata } from "@/lib/types";
import { Inspector } from "./inspector";
import { TransplantControls } from "./transplant-controls";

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
  class_order_differs: true,
};
const outcome = (score: number, activated: boolean) => ({
  ok: true,
  result: { activated, score, threshold: 0.8, revision_id: null, organ_id: null, organ_version: null, validation_errors: [] },
});

function renderSection(state: "Failed" | "Recovering" = "Failed") {
  return render(
    <Inspector
      node={{ contract, state }}
      organ={organ({ organ_id: "lr", feature_schema: ["a", "b"], class_ordering: ["x", "y"] })}
      actions={
        <TransplantControls
          contract={contract}
          target={organ({ organ_id: "lr", feature_schema: ["a", "b"], class_ordering: ["x", "y"] })}
          candidate={organ({ feature_schema: ["b", "a"], class_ordering: ["y", "x"] })}
          onTrained={vi.fn()}
        />
      }
    />,
  );
}

describe("transplant section in the Inspector", () => {
  it("shows compatibility, both adapter mappings and an enabled Start transplant (R12.6)", async () => {
    vi.mocked(api.transplant).mockResolvedValue({ ok: true, result: report } as never);
    renderSection();
    const section = within(screen.getByRole("region", { name: "Transplant" }));
    const compat = await section.findByLabelText("Compatibility");
    expect(compat).toHaveTextContent("Compatible: port types match");
    expect(within(section.getByRole("list", { name: "Feature reordering" })).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "a: 1 → 0",
      "b: 0 → 1",
    ]);
    expect(within(section.getByRole("list", { name: "Class reordering" })).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "x: 1 → 0",
      "y: 0 → 1",
    ]);
    expect((section.getByRole("button", { name: "Start transplant" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("disables Start transplant until the compatibility check returns", () => {
    vi.mocked(api.transplant).mockReturnValue(new Promise(() => {}) as never);
    renderSection();
    expect((screen.getByRole("button", { name: "Start transplant" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("reports a score below the threshold as not activated (R12.6)", async () => {
    vi.mocked(api.transplant).mockImplementation((async (_r: unknown, mode: string) =>
      mode === "check" ? { ok: true, result: report } : outcome(0.5, false)) as never);
    renderSection();
    await screen.findByLabelText("Compatibility");
    fireEvent.click(screen.getByRole("button", { name: "Start transplant" }));
    const result = await screen.findByLabelText("Validation result");
    expect(result).toHaveTextContent("score 0.500 vs threshold 0.800: not activated");
  });
});

describe("Recovering Node_State (R18.4)", () => {
  it("renders the ↻ icon with its text label in the badge and the Inspector", () => {
    const { unmount } = render(<StatusBadge state="Recovering" />);
    const badge = screen.getByLabelText("Status: Recovering");
    expect(badge).toHaveTextContent("↻");
    expect(badge).toHaveTextContent("Recovering");
    unmount();

    vi.mocked(api.transplant).mockReturnValue(new Promise(() => {}) as never);
    renderSection("Recovering");
    expect(screen.getByLabelText("Status: Recovering")).toHaveTextContent("↻Recovering");
  });
});
