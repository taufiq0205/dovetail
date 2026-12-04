import { describe, expect, it } from "vitest";
import { DEMO_STAGES, nextStepLabel, STAGE_EXPLAINERS } from "./guide";
describe("nextStepLabel", () => {
  it.each([
    [0, "Start: Baseline"],
    [1, "Next: Failure"],
    [2, "Next: Fallback"],
    [3, "Next: Transplant"],
    [4, "Next: Reconstruction"],
    [5, "Start again"],
  ])("after %i stages -> %s", (n, label) => {
    expect(nextStepLabel(DEMO_STAGES.slice(0, n))).toBe(label);
  });
});

describe("STAGE_EXPLAINERS", () => {
  it.each(DEMO_STAGES)("%s has non-empty summary, what and why", (s) => {
    const e = STAGE_EXPLAINERS[s];
    for (const v of [e.summary, e.what, e.why]) expect(v.trim()).not.toBe("");
  });
  it("covers exactly the five stages", () => {
    expect(Object.keys(STAGE_EXPLAINERS).sort()).toEqual([...DEMO_STAGES].sort());
  });
});
