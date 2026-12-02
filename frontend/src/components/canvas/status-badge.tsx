import { cn } from "cn";

import { Badge } from "@/components/ui/badge";
import type { NodeState } from "@/lib/types";

/** Icon + text-color token per Node_State; color is never the only signal (R18.3, R18.4). */
export const STATE_META: Record<NodeState, { icon: string; className: string; pulse: boolean }> = {
  Healthy: { icon: "●", className: "text-state-healthy", pulse: false },
  Degraded: { icon: "◐", className: "text-state-degraded", pulse: true },
  Failed: { icon: "✕", className: "text-state-failed", pulse: true },
  Recovering: { icon: "↻", className: "text-state-recovering", pulse: true },
  Idle: { icon: "○", className: "text-state-idle", pulse: false },
  Running: { icon: "▸", className: "text-foreground", pulse: false },
};

export function StatusBadge({ state, className }: { state: NodeState; className?: string }) {
  const meta = STATE_META[state];
  return (
    <Badge
      variant="ghost"
      aria-label={`Status: ${state}`}
      data-state={state}
      className={cn("gap-1.5 px-0 text-[11px]", meta.className, className)}
    >
      <span aria-hidden="true" className="relative inline-grid place-items-center">
        {/* Empty halo, so the span's text stays the glyph. */}
        {meta.pulse && (
          <span className="absolute inset-0 animate-ping rounded-full bg-current opacity-40 motion-reduce:hidden" />
        )}
        {meta.icon}
      </span>
      {state}
    </Badge>
  );
}
