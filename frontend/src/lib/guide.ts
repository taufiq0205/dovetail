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

// Spoken storytelling beats, one per stage (hook, what happens, why it matters, bridge). No scores: the notes strip shows the live ones.
export const PRESENTER_INTRO =
  "Picture a small team of three models. Each was trained on its own, and together they vote on every answer. Over the next few steps we will break one of them and then repair the team. Press the right arrow key and meet the healthy team.";

export const PRESENTER_NOTES: Record<DemoStepName, string> = {
  baseline:
    "Here is our healthy team: three models, each trained separately, voting on every test row. This score is the mark we measure every repair against. Right now nothing is broken, so it is the best the team can do. Next, one of them goes down.",
  failure:
    "Suddenly one member is gone. The logistic regression model is switched off, and its saved file is no longer available. Nothing can bring it back from disk. Real systems lose parts like this too, through a bad deploy or a missing file. So what does the team do?",
  fallback:
    "The other two models carry on, so answers keep coming and nothing crashes. The score dips a little, because the team has lost one voice. That small dip is the gap we want to close. Next, we try to bring in a stand-in.",
  transplant:
    "A stand-in model, trained somewhere else, is offered as a replacement. We do not trust it yet. First we check that it reads the same features, gives the same output shape and lists classes in the same order. Then we score it on validation data. It goes live only if it passes.",
  reconstruction:
    "Now suppose no stand-in exists. We train an apprentice model on the lost model's recorded answers, much like learning from an old logbook. The apprentice wins back only part of the lost accuracy, and how much depends on the dataset. It is a fair repair, not a perfect copy.",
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

/** Label for the Step demo button: names the next unfinished stage, or "Start again" after the last (the demo loops). */
export function nextStepLabel(completed: readonly string[]): string {
  const next = DEMO_STAGES.find((s) => !completed.includes(s));
  if (!next) return "Start again";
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
