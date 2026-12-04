import { describe, expect, it } from "vitest";
import { DEMO_STAGES, nextStepLabel } from "./guide";
describe("nextStepLabel", () => {
  it.each([
    [0, "Start: Baseline"],
    [1, "Next: Failure"],
    [2, "Next: Fallback"],
    [3, "Next: Transplant"],
    [4, "Next: Reconstruction"],
    [5, "Done"],
  ])("after %i stages -> %s", (n, label) => {
    expect(nextStepLabel(DEMO_STAGES.slice(0, n))).toBe(label);
  });
});
