"use client";

import { cn } from "cn";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Area, AreaChart } from "recharts";
import { RunComparison, STAGES, formatMetric } from "@/components/panels/event-panel";
import { Button } from "@/components/ui/button";
import { recoveryGuide } from "@/lib/guide";
import { theme } from "@/lib/theme";
import type { Comparison, VitalSigns } from "@/lib/types";

const PLACEHOLDER = "—";
const formatMemory = (bytes: number) => `${(bytes / 1024 ** 2).toFixed(1)} MB`;

export interface RecoveryPoint {
  stage: (typeof STAGES)[number];
  metric: number;
}
export interface RecoverySummary {
  points: RecoveryPoint[];
  delta: number | null;
}

/** Stages with a metric, in STAGES order; delta is latest minus baseline when both exist (R7.1, R7.2). */
export function recoverySummary(comparison: Comparison | null): RecoverySummary {
  const byStage = new Map(comparison?.rows.map((r) => [r.stage, r.primary_metric]));
  const points = STAGES.flatMap((stage) => {
    const metric = byStage.get(stage);
    return metric == null ? [] : [{ stage, metric }];
  });
  const baseline = points.find((p) => p.stage === "baseline");
  const latest = points.at(-1);
  return { points, delta: baseline && latest ? latest.metric - baseline.metric : null };
}

const REDUCE = "(prefers-reduced-motion: reduce)";
// jsdom and old browsers lack matchMedia; treat that as "motion allowed".
const subscribeReduced = (cb: () => void) => {
  const mq = window.matchMedia?.(REDUCE);
  mq?.addEventListener("change", cb);
  return () => mq?.removeEventListener("change", cb);
};
const prefersReduced = () => window.matchMedia?.(REDUCE).matches ?? false;

/** Counts from 0 to value once on mount (ease-out cubic); later value changes show directly (R11.8, R11.10). */
function CountUp({ value, ms = 900 }: { value: number; ms?: number }) {
  const reduced = useSyncExternalStore(subscribeReduced, prefersReduced, () => false);
  const [p, setP] = useState(0); // tween progress 0..1
  useEffect(() => {
    if (reduced) return;
    let raf = 0;
    const start = performance.now();
    const tick = (t: number) => {
      const next = Math.min(1, (t - start) / ms);
      setP(next); // inside a rAF callback, not synchronously in the effect
      if (next < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [reduced, ms]);
  const shown = reduced || p >= 1 ? value : value * (1 - (1 - p) ** 3);
  return <>{formatMetric(shown)}</>;
}

export function RecoveryCard({
  comparison,
  vitalSigns,
}: {
  comparison: Comparison | null;
  vitalSigns: VitalSigns | null;
}) {
  const [expanded, setExpanded] = useState(false);
  const sparkRef = useRef<HTMLDivElement>(null);
  // Fallbacks match card width minus padding when layout can't be measured (jsdom, SSR).
  const [measured, setMeasured] = useState<number | null>(null);
  const sparkWidth = measured ?? (expanded ? 456 : 296);
  const hasPoints = recoverySummary(comparison).points.length > 0;
  useEffect(() => {
    const el = sparkRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => {
      const w = Math.floor(entry.contentRect.width);
      if (w > 0) setMeasured(w);
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [hasPoints]);
  const { points, delta } = recoverySummary(comparison);
  const metricOf = new Map(points.map((p) => [p.stage, p.metric]));
  const latestStage = points.at(-1)?.stage;
  const sign = delta == null ? "" : delta > 0 ? "+" : delta < 0 ? "−" : "±";

  return (
    <div className={cn("surface-float p-3", expanded ? "w-[480px]" : "w-80")}>
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Recovery</h2>
        <div className="flex items-center gap-2">
          {delta != null && (
            <span className="font-mono text-xs tabular-nums">
              {sign}
              <CountUp value={Math.abs(delta)} /> vs baseline
            </span>
          )}
          <Button
            variant="ghost"
            size="sm"
            aria-expanded={expanded}
            aria-controls="recovery-details"
            onClick={() => setExpanded((e) => !e)}
          >
            Details
          </Button>
        </div>
      </div>
      <p className="mt-1 text-xs text-muted-foreground">{recoveryGuide(comparison?.recovery_threshold)}</p>
      {points.length > 0 ? (
        <div className="mt-2">
          <div ref={sparkRef} role="img" aria-label="Primary metric by stage">
            <AreaChart width={sparkWidth} height={40} data={points} margin={{ top: 2, right: 2, bottom: 2, left: 2 }}>
              <Area
                type="monotone"
                dataKey="metric"
                stroke={theme.accent}
                fill={theme.accent}
                fillOpacity={0.2}
                isAnimationActive={false}
              />
            </AreaChart>
          </div>
          <ol className="mt-2 grid grid-cols-4 gap-2">
            {STAGES.map((stage, i) => {
              const metric = metricOf.get(stage);
              return (
                <li key={stage} data-stage={stage} className="flex flex-col gap-1">
                  <div className="h-1 overflow-hidden rounded-full bg-white/10">
                    {metric != null && (
                      <div
                        className={cn("l-grow h-full w-full", stage === latestStage ? "bg-primary" : "bg-white/25")}
                        style={{ animationDelay: `${i * 150}ms` }}
                      />
                    )}
                  </div>
                  <span className="text-[11px] text-muted-foreground">{stage}</span>
                  <span className="font-mono text-[13px] tabular-nums">
                    {metric == null ? PLACEHOLDER : <CountUp value={metric} />}
                  </span>
                </li>
              );
            })}
          </ol>
        </div>
      ) : (
        <p className="mt-2 text-xs text-muted-foreground">
          Run the baseline on the test split to start the comparison.
        </p>
      )}
      {expanded && (
        <div
          id="recovery-details"
          className="mt-3 max-h-[60vh] space-y-3 overflow-y-auto animate-in fade-in slide-in-from-bottom-2 duration-200"
        >
          <RunComparison comparison={comparison} />
          <VitalSignsList vitals={vitalSigns} majorityBaseline={comparison?.majority_class_baseline ?? null} />
        </div>
      )}
    </div>
  );
}

function Field({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex min-w-0 flex-col">
      <dt className="text-muted-foreground">{label}</dt>
      <dd title={value} className={cn("break-words text-sm", mono && "font-mono tabular-nums")}>{value}</dd>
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
    <dl aria-label="Vital signs" className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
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
