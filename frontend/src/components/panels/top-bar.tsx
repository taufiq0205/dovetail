"use client";

import { cn } from "cn";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import type { ConnectionStatus } from "@/lib/store";
import type { SchemaViolation, ValidationError, VitalSigns } from "@/lib/types";

const PLACEHOLDER = "—";

/** Icon + text per connection status; color is never the only signal (R16.5, R18.3). */
const CONNECTION_META: Record<ConnectionStatus, { icon: string; label: string; className: string }> = {
  open: { icon: "●", label: "Live", className: "text-state-healthy" },
  connecting: { icon: "↻", label: "Connecting", className: "text-state-recovering" },
  closed: { icon: "✕", label: "Disconnected, reconnecting", className: "text-state-failed" },
};

const formatMetric = (value: number) => value.toFixed(3);
const formatMemory = (bytes: number) => `${(bytes / 1024 ** 2).toFixed(1)} MB`;

export interface TopBarProps {
  activeRevisionId: string | null;
  lastWorkingRevisionId: string | null;
  connection: ConnectionStatus;
  vitalSigns: VitalSigns | null;
  /** Majority_Class_Baseline on the same split, from the Run_Comparison. */
  majorityBaseline: number | null;
  onSubmit: () => void;
  onRun: () => void;
  onRollback: () => void;
  onRunDemo: () => void;
  onResetDemo: () => void;
  /** True while POST /demo/run is in flight. */
  demoRunning?: boolean;
  pending: boolean;
  validationErrors?: (ValidationError | SchemaViolation)[];
  requestError?: string | null;
}

export function TopBar({
  activeRevisionId,
  lastWorkingRevisionId,
  connection,
  vitalSigns,
  majorityBaseline,
  onSubmit,
  onRun,
  onRollback,
  onRunDemo,
  onResetDemo,
  demoRunning = false,
  pending,
  validationErrors = [],
  requestError = null,
}: TopBarProps) {
  const message = requestError ?? summarize(validationErrors);
  return (
    <div className="flex flex-col gap-1 px-4 py-2">
      <div className="flex items-center gap-4">
        <span className="text-base font-semibold">Dovetail</span>
        <dl className="flex items-center gap-4 text-xs">
          <Field label="Active revision" value={activeRevisionId ?? PLACEHOLDER} mono />
          <Field label="Last working" value={lastWorkingRevisionId ?? PLACEHOLDER} mono />
        </dl>
        <Separator orientation="vertical" className="h-8" />
        <VitalSignsList vitals={vitalSigns} majorityBaseline={majorityBaseline} />
        <div className="ml-auto flex items-center gap-2">
          <ConnectionIndicator status={connection} />
          <Button variant="outline" onClick={onSubmit} disabled={pending}>
            Submit graph
          </Button>
          <Button onClick={onRun} disabled={pending || !activeRevisionId}>
            Run test split
          </Button>
          <Button
            variant="outline"
            onClick={onRollback}
            disabled={pending || !lastWorkingRevisionId}
            title={lastWorkingRevisionId ? undefined : "No Last_Working_Revision yet"}
          >
            Roll back
          </Button>
          <Button variant="outline" onClick={onRunDemo} disabled={pending || demoRunning}>
            {demoRunning ? "Running demo…" : "Run demo"}
          </Button>
          <Button variant="outline" onClick={onResetDemo} disabled={pending || demoRunning}>
            Reset demo
          </Button>
        </div>
      </div>
      {message ? (
        <p role="alert" className="text-xs text-destructive">
          {message}
        </p>
      ) : null}
    </div>
  );
}

function summarize(errors: (ValidationError | SchemaViolation)[]): string | null {
  if (errors.length === 0) return null;
  const first = errors[0];
  const text = "detail" in first ? first.detail : `${first.path}: ${first.message}`;
  return errors.length === 1 ? text : `${text} (+${errors.length - 1} more)`;
}

function Field({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex flex-col">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className={cn("truncate text-sm", mono && "font-mono tabular-nums")}>{value}</dd>
    </div>
  );
}

function VitalSignsList({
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

function ConnectionIndicator({ status }: { status: ConnectionStatus }) {
  const meta = CONNECTION_META[status];
  return (
    <Badge
      variant="outline"
      role="status"
      aria-label={`Event stream: ${meta.label}`}
      data-connection={status}
      className={meta.className}
    >
      <span aria-hidden="true">{meta.icon}</span>
      {meta.label}
    </Badge>
  );
}
