import type { DemoStepName } from "@/lib/types";

export const DEMO_STAGES: DemoStepName[] = ["baseline", "failure", "fallback", "transplant", "reconstruction"];

// One sentence per stage, shortened from DEMO_GUIDE.md "What to say". Scores come from the run, not from here.
const CAPTIONS: Record<DemoStepName, string> = {
  baseline: "Baseline: three classifiers combine their predictions on the held-out test split.",
  failure: "Failure: the logistic regression node is disabled and its saved model is unavailable.",
  fallback: "Fallback: the remaining classifiers still predict every test row, with lower macro-F1.",
  transplant: "Transplant: a separately trained model is checked for compatibility and scored before activation.",
  reconstruction: "Reconstruction: a student model learns from the lost classifier's archived predictions.",
};

/** Caption for the latest finished stage, or null before the first step. */
export function stageCaption(completed: readonly string[]): string | null {
  const latest = [...DEMO_STAGES].reverse().find((s) => completed.includes(s));
  return latest ? CAPTIONS[latest] : null;
}
