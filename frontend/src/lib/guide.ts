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

/** Label for the Step demo button: names the next unfinished stage, or "Done" after the last. */
export function nextStepLabel(completed: readonly string[]): string {
  const next = DEMO_STAGES.find((s) => !completed.includes(s));
  if (!next) return "Done";
  const name = next[0].toUpperCase() + next.slice(1);
  return `${completed.length === 0 ? "Start" : "Next"}: ${name}`;
}
// First-run panel descriptions. Wording lives here; the recovery target comes from the run, not from here.
export const ORGAN_LIBRARY_GUIDE =
  "Trained models you can drag onto the canvas. Each one is an interchangeable 'organ' in the classifier.";
export const EVENT_LOG_GUIDE = "A timeline of everything that happens: runs, failures, repairs. Newest first.";
export function recoveryGuide(threshold?: number | null): string {
  const target = threshold == null ? "" : `, compared with the ${parseFloat((threshold * 100).toFixed(1))}% target`;
  return `Shows how much accuracy each repair wins back after a model fails${target}.`;
}
