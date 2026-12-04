"use client";

import { cn } from "cn";
import { useEffect, useState } from "react";
import { formatMetric } from "@/components/panels/event-panel";
import { DEMO_STAGES, PRESENTER_INTRO, PRESENTER_NOTES } from "@/lib/guide";
import { formatElapsed, TIMER_BUDGET_S } from "@/lib/presenter";
import type { Comparison } from "@/lib/types";

const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

// Comparison stage whose score belongs to each demo stage; failure has none.
const STAGE_SCORE = { baseline: "baseline", fallback: "degraded", transplant: "transplanted", reconstruction: "reconstructed" } as const;

/** Whole seconds since the first stage finished; stops at the last stage, zero before the first. */
export function usePresenterTimer(completed: number, total: number): number {
  const phase = completed === 0 ? "idle" : completed >= total ? "done" : "running";
  const [prev, setPrev] = useState(phase);
  const [seconds, setSeconds] = useState(0);
  // Adjust during render when the phase changes: zero on reset, restart when a run begins.
  if (phase !== prev) {
    setPrev(phase);
    if (phase === "idle" || (phase === "running" && prev === "idle")) setSeconds(0);
  }
  useEffect(() => {
    if (phase !== "running") return;
    const id = setInterval(() => setSeconds((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, [phase]);
  return seconds;
}

export function PresenterNotes({
  demoCompleted,
  comparison,
  onRestart,
  restartDisabled = false,
}: {
  demoCompleted: readonly string[];
  comparison: Comparison | null;
  onRestart?: () => void;
  restartDisabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const done = DEMO_STAGES.filter((s) => demoCompleted.includes(s));
  const current = done.at(-1);
  const next = DEMO_STAGES.find((s) => !demoCompleted.includes(s));
  const elapsed = usePresenterTimer(done.length, DEMO_STAGES.length);
  const scoreStage = current && current in STAGE_SCORE ? STAGE_SCORE[current as keyof typeof STAGE_SCORE] : undefined;
  const score = comparison?.rows.find((r) => r.stage === scoreStage)?.primary_metric;
  const over = elapsed > TIMER_BUDGET_S;
  const hint = next ? `Space: Next: ${cap(next)}` : "Space: Start again";

  return (
    <section role="region" aria-label="Presenter notes" className="surface-float text-sm">
      <div className="flex items-center gap-3 px-3 py-1.5">
        <button
          type="button"
          aria-expanded={open}
          aria-controls="presenter-notes-body"
          onClick={() => setOpen(!open)}
          className="font-medium underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-ring"
        >
          {open ? "Hide notes" : "Show notes"}
        </button>
        <span className="min-w-0 flex-1 truncate text-muted-foreground">{hint}</span>
        <span
          role="timer"
          aria-label="Elapsed time"
          className={cn("font-mono tabular-nums", over ? "text-state-degraded" : "text-muted-foreground")}
        >
          {formatElapsed(elapsed)} / {formatElapsed(TIMER_BUDGET_S)}
        </span>
        {!next && onRestart && (
          <button
            type="button"
            onClick={onRestart}
            disabled={restartDisabled}
            className="rounded border border-border px-2 py-0.5 font-medium hover:bg-accent focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50"
          >
            Start again
          </button>
        )}
      </div>
      <div id="presenter-notes-body" hidden={!open} className="space-y-2 border-t border-border px-3 py-2 motion-safe:animate-in motion-safe:fade-in">
        <p className="text-xs text-muted-foreground">
          Keys: Space or → next step (start again at the end), ← or R reset. Shortcuts pause while you type or the command palette is open.
        </p>
        <p className="max-w-prose text-base leading-relaxed">{current ? PRESENTER_NOTES[current] : PRESENTER_INTRO}</p>
        {scoreStage && score != null && (
          <>
            <dl aria-label="Live scores" className="flex gap-1.5">
              <dt className="text-muted-foreground">{cap(scoreStage)}</dt>
              <dd className="font-mono tabular-nums">{formatMetric(score)}</dd>
            </dl>
            <p className="text-xs text-muted-foreground">Primary metric, test split.</p>
          </>
        )}
      </div>
    </section>
  );
}
