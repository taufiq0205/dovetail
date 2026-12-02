"use client";

import { cn } from "cn";
import { useEffect, useState } from "react";
import { CommandPalette, type PaletteAction } from "@/components/panels/command-palette";
import { NODE_TYPES } from "@/components/panels/organ-library";
import { Button } from "@/components/ui/button";
import type { ConnectionStatus } from "@/lib/store";
import type { NodeKind, SchemaViolation, ValidationError, VitalSigns } from "@/lib/types";

const PLACEHOLDER = "—";

/** Icon + text per connection status; color is never the only signal (R16.5, R18.3). */
const CONNECTION_META: Record<ConnectionStatus, { label: string; dot: string }> = {
  open: { label: "Live", dot: "bg-state-healthy" },
  connecting: { label: "Connecting", dot: "bg-state-recovering" },
  closed: { label: "Disconnected, reconnecting", dot: "bg-state-failed" },
};

const formatMetric = (value: number) => value.toFixed(3);
const formatMemory = (bytes: number) => `${(bytes / 1024 ** 2).toFixed(1)} MB`;

export interface TopBarProps {
  activeRevisionId: string | null;
  lastWorkingRevisionId: string | null;
  connection: ConnectionStatus;
  onSubmit: () => void;
  onRun: () => void;
  onRollback: () => void;
  onRunDemo: () => void;
  onResetDemo: () => void;
  onAddNode: (kind: NodeKind) => void;
  /** True while POST /demo/run is in flight. */
  demoRunning?: boolean;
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
  onAddNode,
  demoRunning = false,
  pending,
  validationErrors = [],
  requestError = null,
}: TopBarProps) {
  const [open, setOpen] = useState(false);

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

  const actions: PaletteAction[] = [
    { label: "Submit graph", onSelect: onSubmit, disabled: pending },
    { label: "Run test split", onSelect: onRun, disabled: pending || !activeRevisionId },
    { label: "Roll back", onSelect: onRollback, disabled: pending || !lastWorkingRevisionId },
    { label: demoRunning ? "Running demo…" : "Run demo", onSelect: onRunDemo, disabled: pending || demoRunning },
    { label: "Reset demo", onSelect: onResetDemo, disabled: pending || demoRunning },
    ...NODE_TYPES.map((t) => ({ label: `Add ${t.label}`, onSelect: () => onAddNode(t.kind) })),
  ];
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
        <Button variant="outline" onClick={() => setOpen(true)}>
          Actions <kbd className="font-mono text-xs text-muted-foreground">⌘K</kbd>
        </Button>
        <Button onClick={onRun} disabled={pending || !activeRevisionId}>
          Run
        </Button>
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

function Field({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex flex-col">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className={cn("truncate text-sm", mono && "font-mono tabular-nums")}>{value}</dd>
    </div>
  );
}

export function VitalSignsList({
  vitals,
  majorityBaseline,
}: {
  vitals: VitalSigns | null;
  majorityBaseline: number | null;
}) {
  const metric = vitals?.primary_metric;
  return (
    <dl aria-label="Vital signs" className="flex items-center gap-4 text-xs">
      <Field
        label={majorityBaseline == null ? "Primary metric" : `Primary metric (majority ${formatMetric(majorityBaseline)})`}
        value={metric == null ? PLACEHOLDER : formatMetric(metric)}
        mono
      />
      <Field
        label="Mean confidence"
        value={vitals ? formatMetric(vitals.mean_confidence) : PLACEHOLDER}
        mono
      />
      <Field
        label="Total latency"
        value={vitals ? `${vitals.total_latency_ms.toFixed(1)} ms` : PLACEHOLDER}
        mono
      />
      <Field
        label="Rows completed"
        value={vitals ? String(vitals.completed_predictions) : PLACEHOLDER}
        mono
      />
      <Field
        label="Peak memory"
        value={vitals ? formatMemory(vitals.peak_memory_bytes) : PLACEHOLDER}
        mono
      />
    </dl>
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
