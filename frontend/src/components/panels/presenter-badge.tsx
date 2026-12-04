"use client";

/** Top-center pill that says presenter mode is on and how to leave it. */
export function PresenterBadge({ onExit }: { onExit: () => void }) {
  return (
    <div
      data-region="presenter-badge"
      role="status"
      aria-label="Presenter mode is on"
      className="surface-float absolute left-1/2 top-4 flex -translate-x-1/2 items-center gap-2 px-3 py-1.5 text-xs"
    >
      <span aria-hidden className="size-2 animate-pulse rounded-full bg-primary motion-reduce:animate-none" />
      <span className="font-medium">Presenter mode</span>
      <span className="text-muted-foreground">Space next · ← reset</span>
      <button
        type="button"
        onClick={onExit}
        className="rounded px-1.5 py-0.5 text-muted-foreground hover:text-foreground focus-visible:outline focus-visible:outline-2"
      >
        Exit
      </button>
    </div>
  );
}
