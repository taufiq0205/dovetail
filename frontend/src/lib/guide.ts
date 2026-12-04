import type { DemoStepName } from "@/lib/types";

export const DEMO_STAGES: DemoStepName[] = ["baseline", "failure", "fallback", "transplant", "reconstruction"];

// One plain sentence per stage, written for beginners. Scores come from the run, not from here.
const CAPTIONS: Record<DemoStepName, string> = {
  baseline: "Baseline: three models vote together. This score is the healthy reference.",
  failure: "Failure: one of the three models is switched off, as if it broke.",
  fallback: "Fallback: the other two models keep working, and the score dips a little.",
  transplant: "Transplant: a new model is tested first, and used only if it passes the checks.",
  reconstruction: "Reconstruction: a new model learns to copy the lost one from its past answers.",
};

export interface StageExplainer {
  /** One line for a tooltip. */
  summary: string;
  /** What Dovetail just did. */
  what: string;
  /** Why it matters. */
  why: string;
}

// Plain-language wording from DEMO_GUIDE.md and DOVETAIL.md section 4. No scores: those come from the run.
export const STAGE_EXPLAINERS: Record<DemoStepName, StageExplainer> = {
  baseline: {
    summary: "Three classifiers vote on every test row.",
    what: "Dovetail combined three separately trained classifiers into one ensemble and scored it on the held-out test split.",
    why: "This is the healthy reference, like a car's normal fuel economy: every later stage is measured against it.",
  },
  failure: {
    summary: "The logistic regression model is disabled and its saved file is unavailable.",
    what: "Dovetail switched off the logistic regression classifier and made its saved model file unavailable, as if the part had broken.",
    why: "Like a failed sensor in a car, the system has to keep working without a component it can no longer reach.",
  },
  fallback: {
    summary: "The remaining models still predict every row, with lower accuracy.",
    what: "The two remaining classifiers kept predicting every test row without the failed one, and accuracy dipped.",
    why: "Like a plane flying on its remaining engines, the system degrades gracefully instead of stopping.",
  },
  transplant: {
    summary: "A separately trained model replaces the failed one, only if it passes the checks.",
    what: "Dovetail checked that a separately trained model has matching features, output shape and class order, adapted it if needed, and scored it on validation data. It is activated only if it passes the threshold.",
    why: "Like a donor organ, a replacement is matched and tested before it is put to work.",
  },
  reconstruction: {
    summary: "A new student model learns from the failed model's recorded behavior.",
    what: "Dovetail trained a new student model on the failed model's recorded inputs and outputs (class probabilities when available, labels otherwise), then measured it on held-out history.",
    why: "Like an apprentice learning from a retired expert's logbook, the lost skill can be rebuilt without the original.",
  },
};

// What to say aloud at each stage, 1-2 short sentences. No scores: the notes strip shows the live ones.
export const PRESENTER_NOTES: Record<DemoStepName, string> = {
  baseline: "Three separately trained models vote on every test row. This healthy score is what we measure every repair against.",
  failure: "Now one model breaks: it is switched off and its saved file is gone. Watch how the system reacts.",
  fallback: "The other two models keep answering, so nothing stops. The score dips, and that dip is the gap we want to close.",
  transplant: "A model trained separately is checked first: right features, right outputs, good validation score. It goes live only if it passes.",
  reconstruction: "If no replacement exists, a new model learns from the lost one's recorded answers. It rebuilds the behavior without the original.",
};

function latestStage(completed: readonly string[]): DemoStepName | undefined {
  return [...DEMO_STAGES].reverse().find((s) => completed.includes(s));
}

/** Explainer for the latest finished stage, or null before the first step. */
export function currentExplainer(completed: readonly string[]): StageExplainer | null {
  const latest = latestStage(completed);
  return latest ? STAGE_EXPLAINERS[latest] : null;
}

/** Caption for the latest finished stage, or null before the first step. */
export function stageCaption(completed: readonly string[]): string | null {
  const latest = latestStage(completed);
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
