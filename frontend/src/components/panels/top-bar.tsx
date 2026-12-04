"use client";

import { cn } from "cn";
import { useEffect, useState } from "react";
import { CommandPalette, type PaletteAction } from "@/components/panels/command-palette";
import { NODE_TYPES } from "@/components/panels/organ-library";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { presenterKeyAction } from "@/lib/presenter";
import type { ConnectionStatus } from "@/lib/store";
import { currentExplainer, DEMO_STAGES, nextStepLabel, STAGE_EXPLAINERS, stageCaption } from "@/lib/guide";
import type { NodeKind, SchemaViolation, ValidationError } from "@/lib/types";

const PLACEHOLDER = "—";

/** Icon + text per connection status; color is never the only signal (R16.5, R18.3). */
const CONNECTION_META: Record<ConnectionStatus, { label: string; dot: string }> = {
  open: { label: "Live", dot: "bg-state-healthy" },
  connecting: { label: "Connecting", dot: "bg-state-recovering" },
  closed: { label: "Disconnected, reconnecting", dot: "bg-state-failed" },
};

export interface TopBarProps {
  activeRevisionId: string | null;
  lastWorkingRevisionId: string | null;
  connection: ConnectionStatus;
  onSubmit: () => void;
  onRun: () => void;
  onRollback: () => void;
  onRunDemo: () => void;
  onResetDemo: () => void;
  onOpenDatasets?: () => void;
  onAddNode: (kind: NodeKind) => void;
  /** True while POST /demo/run is in flight. */
  demoRunning?: boolean;
  /** Stages finished so far (store.demoCompleted). */
  demoCompleted?: string[];
  /** Advance the demo by one stage. */
  onStepDemo?: () => void;
  /** Hide the stage caption. */
  onHideGuide?: () => void;
  onShowGuide?: () => void;
  guideDismissed?: boolean;
  presenterMode?: boolean;
  onTogglePresenter?: () => void;
  pending: boolean;
  validationErrors?: (ValidationError | SchemaViolation)[];
  requestError?: string | null;
}

const errorText = (e: ValidationError | SchemaViolation) => ("detail" in e ? e.detail : `${e.path}: ${e.message}`);

export function TopBar({
  activeRevisionId,
  lastWorkingRevisionId,
  connection,
  onSubmit,
  onRun,
  onRollback,
  onRunDemo,
  onResetDemo,
  onOpenDatasets,
  onAddNode,
  demoRunning = false,
  demoCompleted = [],
  onStepDemo,
  onHideGuide,
  onShowGuide,
  guideDismissed = false,
  presenterMode = false,
  onTogglePresenter,
  pending,
  validationErrors = [],
  requestError = null,
}: TopBarProps) {
  const [open, setOpen] = useState(false);
  // Stores the caption it was opened for, so it collapses by itself when the stage advances.
  const [explainedFor, setExplainedFor] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Presenter shortcuts reuse the Step/Reset handlers and their busy guards.
  const busy = pending || demoRunning;
  useEffect(() => {
    if (!presenterMode) return;
    const onKey = (e: KeyboardEvent) => {
      const action = presenterKeyAction(e, { busy, demoCompleted, paletteOpen: open });
      if (action === "step" && onStepDemo) onStepDemo();
      else if (action === "reset") onResetDemo();
      else return;
      if (e.key !== "r" && e.key !== "R") e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [presenterMode, busy, demoCompleted, open, onStepDemo, onResetDemo]);

  const actions: PaletteAction[] = [
    { label: "Submit graph", onSelect: onSubmit, disabled: pending },
    { label: "Run test split", onSelect: onRun, disabled: pending || !activeRevisionId },
    { label: "Roll back", onSelect: onRollback, disabled: pending || !lastWorkingRevisionId },
    { label: demoRunning ? "Running demo…" : "Run demo", onSelect: onRunDemo, disabled: pending || demoRunning },
    { label: "Reset demo", onSelect: onResetDemo, disabled: pending || demoRunning },
    { label: "Use different dataset", onSelect: () => onOpenDatasets?.(), disabled: !onOpenDatasets },
    { label: "Show guide", onSelect: () => onShowGuide?.() },
    { label: "Presenter mode", onSelect: () => onTogglePresenter?.(), disabled: !onTogglePresenter },
    ...NODE_TYPES.map((t) => ({ label: `Add ${t.label}`, onSelect: () => onAddNode(t.kind) })),
  ];
  const caption = guideDismissed ? null : stageCaption(demoCompleted);
  const explainer = currentExplainer(demoCompleted);
  const explainKey = demoCompleted.length > 0 ? caption : null;
  const explainOpen = explainedFor !== null && explainedFor === explainKey;
  const allDone = DEMO_STAGES.every((s) => demoCompleted.includes(s));
  // After the last stage the step button restarts the demo (same handler as Reset demo).
  const onStep = allDone ? onResetDemo : onStepDemo;
  const cueStep = !pending && !demoRunning && !!onStep;
  const hasMessage = requestError != null || validationErrors.length > 0;

  return (
    <>
      <div className="surface-float absolute left-4 top-4 flex h-9 items-center gap-2 px-3 text-sm">
        <span className="font-semibold">Dovetail</span>
        <span className="text-muted-foreground">/</span>
        <span className="font-mono tabular-nums">{activeRevisionId ?? PLACEHOLDER}</span>
        <LiveDot status={connection} />
      </div>
      <div className="absolute right-4 top-4 flex gap-2">
        <div role="group" aria-label="Demo stages" className="surface-float flex items-center gap-1 px-2">
          {DEMO_STAGES.map((s) => {
            const done = demoCompleted.includes(s);
            const name = s[0].toUpperCase() + s.slice(1);
            const { summary } = STAGE_EXPLAINERS[s];
            return (
              <Tooltip key={s}>
                <TooltipTrigger
                  render={
                    <span
                      role="img"
                      tabIndex={0}
                      aria-label={`${name}: ${summary} (${done ? "done" : "pending"})`}
                      data-done={done}
                      className={cn(
                        "size-2 rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                        done ? "bg-state-healthy" : "bg-muted-foreground/30",
                      )}
                    />
                  }
                />
                <TooltipContent side="bottom">{`${name}: ${summary}`}</TooltipContent>
              </Tooltip>
            );
          })}
        </div>
        <Button
          variant="outline"
          onClick={onStep}
          disabled={pending || !onStep}
          className={cn(cueStep && "animate-cue-ring motion-reduce:animate-none")}
        >
          {nextStepLabel(demoCompleted)}
        </Button>
        <Button variant="outline" onClick={() => setOpen(true)}>
          Actions <kbd className="font-mono text-xs text-muted-foreground">⌘K</kbd>
        </Button>
        <Button onClick={onRun} disabled={pending || !activeRevisionId}>
          Run
        </Button>
      </div>
      <div aria-live="polite" className="absolute right-4 top-16 max-w-sm">
        {caption && (
          <div className="surface-float px-3 py-2 text-xs text-muted-foreground">
            <p className="flex items-start gap-2">
              <span>{caption}</span>
              <button type="button" onClick={onHideGuide} className="shrink-0 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-ring">
                Hide
              </button>
            </p>
            {explainer && (
              <>
                <button
                  type="button"
                  aria-expanded={explainOpen}
                  aria-controls="stage-explainer"
                  onClick={() => setExplainedFor(explainOpen ? null : explainKey)}
                  className="mt-1 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-ring"
                >
                  What&apos;s this?
                </button>
                <div id="stage-explainer" hidden={!explainOpen} className="mt-1 space-y-1">
                  <p>{explainer.what}</p>
                  <p>{explainer.why}</p>
                </div>
              </>
            )}
          </div>
        )}
      </div>
      {hasMessage ? (
        <div role="alert" className="surface-float absolute left-1/2 top-16 max-w-xl -translate-x-1/2 px-3 py-2 text-xs text-destructive">
          {requestError != null ? <p>{requestError}</p> : null}
          {validationErrors.length > 0 ? (
            <ul>
              {validationErrors.map((e, i) => (
                <li key={i}>{errorText(e)}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
      {open && <CommandPalette open onClose={() => setOpen(false)} actions={actions} />}
    </>
  );
}

function LiveDot({ status }: { status: ConnectionStatus }) {
  const meta = CONNECTION_META[status];
  return (
    <span
      role="status"
      aria-label={`Event stream: ${meta.label}`}
      data-connection={status}
      className="relative inline-grid size-2 place-items-center"
    >
      {status === "open" && (
        <span className={cn("absolute inset-0 animate-ping rounded-full opacity-40 motion-reduce:hidden", meta.dot)} />
      )}
      <span className={cn("relative size-2 rounded-full", meta.dot)} />
    </span>
  );
}
