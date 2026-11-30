import { cn } from "cn";

import { Badge } from "@/components/ui/badge";
import type { NodeState } from "@/lib/types";

/** Icon + text-color token per Node_State; color is never the only signal (R18.3, R18.4). */
export const STATE_META: Record<NodeState, { icon: string; className: string }> = {
  Healthy: { icon: "●", className: "text-state-healthy" },
  Degraded: { icon: "◐", className: "text-state-degraded" },
  Failed: { icon: "✕", className: "text-state-failed" },
  Recovering: { icon: "↻", className: "text-state-recovering" },
  Idle: { icon: "○", className: "text-state-idle" },
  Running: { icon: "▸", className: "text-foreground" },
};

export function StatusBadge({ state, className }: { state: NodeState; className?: string }) {
  const meta = STATE_META[state];
  return (
    <Badge
      variant="outline"
      aria-label={`Status: ${state}`}
      data-state={state}
      className={cn(meta.className, className)}
    >
      <span aria-hidden="true">{meta.icon}</span>
      {state}
    </Badge>
  );
}
