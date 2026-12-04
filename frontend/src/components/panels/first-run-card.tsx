"use client";

import { Button } from "@/components/ui/button";

export interface FirstRunCardProps {
  /** Card is shown only until the first demo stage has run. */
  started: boolean;
  /** Presenter notes already guide the demo and occupy the bottom of the canvas. */
  presenterMode?: boolean;
  dismissed: boolean;
  pending: boolean;
  onStepDemo: () => void;
  onRunDemo: () => void;
  onDismiss: () => void;
}

/** Empty-state hint centered over the canvas. Only the card takes pointer events, so pan/zoom still works around it. */
export function FirstRunCard({ started, presenterMode, dismissed, pending, onStepDemo, onRunDemo, onDismiss }: FirstRunCardProps) {
  if (started || dismissed || presenterMode) return null;
  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-16 flex justify-center p-4">
      <section aria-labelledby="first-run-title" className="surface-float pointer-events-auto flex max-w-xl flex-col gap-3 p-5">
        <h2 id="first-run-title" className="text-lg font-semibold">
          Break a model. Watch the system recover.
        </h2>
        <p className="text-sm text-muted-foreground">
          This canvas is one classifier built from separate parts. A Data Source feeds a Preprocessor, three models
          (the &quot;organs&quot;) each make a prediction, and the Combiner merges their votes into the Output.
        </p>
        <ol className="list-decimal space-y-1 pl-5 text-sm text-muted-foreground">
          <li>Press Step demo to score the healthy team.</li>
          <li>Keep pressing it: one model fails, then Dovetail repairs it by transplant and by reconstruction.</li>
          <li>Watch the Recovery card (bottom right) to see how much accuracy each repair wins back.</li>
        </ol>
        <p className="text-xs text-muted-foreground">You can also click any node to inspect it, or press Run all to see everything at once.</p>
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
