"use client";

import { Button } from "@/components/ui/button";

export interface FirstRunCardProps {
  /** Card is shown only before the first graph exists. */
  hasGraph: boolean;
  dismissed: boolean;
  pending: boolean;
  onStepDemo: () => void;
  onRunDemo: () => void;
  onDismiss: () => void;
}

/** Empty-state hint centered over the canvas. Only the card takes pointer events, so pan/zoom still works around it. */
export function FirstRunCard({ hasGraph, dismissed, pending, onStepDemo, onRunDemo, onDismiss }: FirstRunCardProps) {
  if (hasGraph || dismissed) return null;
  return (
    <div className="pointer-events-none absolute inset-0 grid place-items-center p-4">
      <section aria-labelledby="first-run-title" className="surface-float pointer-events-auto flex max-w-md flex-col gap-3 p-5">
        <h2 id="first-run-title" className="text-lg font-semibold">
          Break a model. Watch the system recover.
        </h2>
        <p className="text-sm text-muted-foreground">
          Three classifiers vote, one fails, and Dovetail repairs the ensemble two ways.
        </p>
        <div className="flex gap-2">
          <Button onClick={onStepDemo} disabled={pending}>
            Step demo
          </Button>
          <Button variant="outline" onClick={onRunDemo} disabled={pending}>
            Run all
          </Button>
          <Button variant="ghost" className="ml-auto" onClick={onDismiss}>
            Hide
          </Button>
        </div>
      </section>
    </div>
  );
}
