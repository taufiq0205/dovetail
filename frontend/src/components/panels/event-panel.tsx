"use client";

import {
  Bar,
  BarChart,
  LabelList,
  ReferenceLine,
  XAxis,
  YAxis,
} from "recharts";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { EVENT_LOG_GUIDE } from "@/lib/guide";
import { stateColors, theme } from "@/lib/theme";
import { useGraphStore } from "@/lib/store";
import type { Comparison, Distillation, Examples, Repair, RunComparisonRow, RunEvent } from "@/lib/types";

export const STAGES = ["baseline", "degraded", "transplanted", "reconstructed"] as const;

const CHART_WIDTH = 440;
const CHART_HEIGHT = 176;

export const formatMetric = (value: number) => value.toFixed(4);

function formatTime(timestamp: string) {
  const date = new Date(timestamp);
  return Number.isNaN(date.getTime())
    ? timestamp
    : date.toLocaleTimeString("en-GB", { hour12: false });
}

const pct = (v: number) => `${parseFloat((v * 100).toFixed(1))}%`;

const num = (v: unknown) => (typeof v === "number" ? formatMetric(v) : "—");

/** Summary line for demo events (R19.3); null for every other event type. */
function demoSummary(event: RunEvent) {
  const p = event.payload;
  if (event.event_type === "demo_step") {
    const revision = typeof p.revision_id === "string" && p.revision_id ? p.revision_id : event.revision_id;
    return (
      <span className="text-xs">
        Step <span className="font-medium">{String(p.step)}</span>, revision{" "}
        <span className="font-mono">{revision || "—"}</span>, primary metric{" "}
        <span className="font-mono tabular-nums">{num(p.primary_metric)}</span>
      </span>
    );
  }
  if (event.event_type === "demo_check_failed") {
    return (
      <span className="text-xs text-destructive">
        Check failed at <span className="font-medium">{String(p.step)}</span>: measured{" "}
        <span className="font-mono tabular-nums">{num(p.measured)}</span>, threshold{" "}
        <span className="font-mono tabular-nums">{num(p.threshold)}</span>
      </span>
    );
  }
  return null;
}

export function EventLog({ events }: { events: RunEvent[] }) {
  return (
    <Card size="sm" className="min-h-0">
      <CardHeader>
        <CardTitle>Event log</CardTitle>
        <CardDescription>{events.length} events</CardDescription>
        <CardDescription className="text-xs">{EVENT_LOG_GUIDE}</CardDescription>
      </CardHeader>
      <CardContent className="min-h-0 flex-1">
        {events.length === 0 ? (
          <p className="text-muted-foreground">
            No events yet. Run the graph to see events here.
          </p>
        ) : (
          <ScrollArea className="h-48">
            <ol aria-label="Run events" className="flex flex-col gap-1">
              {/* Newest first; the index keys are stable because events are only appended. */}
              {events
                .map((event, index) => ({ event, index }))
                .reverse()
                .map(({ event, index }) => (
                  <li
                    key={index}
                    className="grid grid-cols-[auto_1fr] gap-x-3 border-b border-border py-1 last:border-b-0"
                  >
                    <time
                      dateTime={event.timestamp}
                      className="font-mono text-xs text-muted-foreground tabular-nums"
                    >
                      {formatTime(event.timestamp)}
                    </time>
                    <span className="font-medium">{event.event_type}</span>
                    <span />
                    {demoSummary(event) ?? <span className="text-xs text-muted-foreground">
                      Revision <span className="font-mono">{event.revision_id}</span>
                      {event.node_ids.length > 0 ? (
                        <>
                          {", nodes "}
                          <span className="font-mono">{event.node_ids.join(", ")}</span>
                        </>
                      ) : null}
                    </span>}
                  </li>
                ))}
            </ol>
          </ScrollArea>
        )}
      </CardContent>
    </Card>
  );
}

export function RunComparison({ comparison }: { comparison: Comparison | null }) {
  const byStage = new Map(comparison?.rows.map((row) => [row.stage, row]));
  const chartData = STAGES.flatMap((stage) => {
    const metric = byStage.get(stage)?.primary_metric;
    return metric == null ? [] : [{ stage, metric }];
  });
  const majority = comparison?.majority_class_baseline;

  return (
    <Card size="sm" className="min-h-0">
      <CardHeader>
        <CardTitle>Run comparison</CardTitle>
        <CardDescription>
          {majority == null ? (
            "Primary metric on the test split"
          ) : (
            <>
              Majority-class baseline{" "}
              <span className="font-mono tabular-nums">{formatMetric(majority)}</span>
              {comparison?.beats_majority == null ? null : (
                <Badge
                  variant={comparison.beats_majority ? "secondary" : "destructive"}
                  className="ml-2"
                >
                  {comparison.beats_majority
                    ? "Baseline beats majority class"
                    : "Baseline does not beat majority class"}
                </Badge>
              )}
            </>
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="py-1 font-normal">Stage</th>
              <th scope="col" className="py-1 font-normal">Revision</th>
              <th scope="col" className="py-1 text-right font-normal">Primary metric</th>
              <th scope="col" className="py-1 text-right font-normal">Latency (ms)</th>
              <th scope="col" className="py-1 text-right font-normal">Predictions</th>
            </tr>
          </thead>
          <tbody>
            {STAGES.map((stage) => (
              <ComparisonRow key={stage} stage={stage} row={byStage.get(stage)} testRows={comparison?.test_rows} />
            ))}
          </tbody>
        </table>
        <ReconstructionMetrics comparison={comparison} />
        <DistillationComparison distillation={comparison?.distillation} />
        <RepairComparison repairs={comparison?.repairs ?? []} />
        <HeldOutExamples />
        {chartData.length > 0 ? (
          <div
            role="img"
            aria-label="Primary metric by stage, values listed in the table above"
            // Fixed chart size scaled by the SVG viewBox: renders without layout measurement (jsdom, SSR).
            className="[&_.recharts-wrapper]:max-w-full [&_svg]:h-auto [&_svg]:max-w-full"
          >
            <BarChart
              width={CHART_WIDTH}
              height={CHART_HEIGHT}
              data={chartData}
              layout="vertical"
              margin={{ top: 20, right: 48, bottom: 4, left: 8 }}
            >
              <XAxis
                type="number"
                domain={[0, 1]}
                stroke={theme.textMuted}
                tick={{ fill: theme.textMuted, fontSize: 11 }}
              />
              <YAxis
                type="category"
                dataKey="stage"
                width={96}
                stroke={theme.textMuted}
                tick={{ fill: theme.text, fontSize: 12 }}
              />
              <Bar dataKey="metric" fill={stateColors.healthy} isAnimationActive={false}>
                <LabelList
                  dataKey="metric"
                  position="right"
                  formatter={(value) =>
                    typeof value === "number" ? formatMetric(value) : String(value ?? "")
                  }
                  fill={theme.text}
                  fontSize={12}
                />
              </Bar>
              {majority == null ? null : (
                <ReferenceLine
                  x={majority}
                  stroke={stateColors.degraded}
                  strokeDasharray="4 3"
                  label={{
                    value: `Majority ${formatMetric(majority)}`,
                    position: "top",
                    fill: stateColors.degraded,
                    fontSize: 11,
                  }}
                />
              )}
            </BarChart>
          </div>
        ) : (
          <p className="text-muted-foreground">
            Run the baseline on the test split to start the comparison.
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function ComparisonRow({ stage, row, testRows }: { stage: string; row?: RunComparisonRow; testRows?: number }) {
  return (
    <tr data-stage={stage} className="border-t border-border">
      <th scope="row" className="py-1 font-medium capitalize">{stage}</th>
      {row ? (
        <>
          <td className="py-1 font-mono text-xs">{row.revision_id}</td>
          <td className="py-1 text-right font-mono tabular-nums">
            {row.primary_metric == null ? "n/a" : formatMetric(row.primary_metric)}
          </td>
          <td className="py-1 text-right font-mono tabular-nums">
            {row.total_latency_ms.toFixed(1)}
          </td>
          <td className="py-1 text-right font-mono tabular-nums">
            {testRows == null ? row.completed_predictions : `${row.completed_predictions} / ${testRows}`}
          </td>
        </>
      ) : (
        <td colSpan={4} className="py-1 text-muted-foreground">Not run yet</td>
      )}
    </tr>
  );
}

function ReconstructionMetrics({ comparison }: { comparison: Comparison | null }) {
  const c = comparison;
  if (c?.agreement == null && c?.majority_prediction_agreement == null && c?.gap_recovery == null && !c?.gap_recovery_undefined) return null;
  const show = (v: number | null | undefined) => (v == null ? "n/a" : formatMetric(v));
  const belowTarget =
    c.gap_recovery != null && c.recovery_threshold != null && c.gap_recovery < c.recovery_threshold;
  return (
    <dl aria-label="Reconstruction metrics" className="grid grid-cols-[repeat(auto-fit,minmax(8rem,1fr))] gap-2 text-sm">
      <div>
        <dt className="break-words text-xs text-muted-foreground">Agreement</dt>
        <dd className="font-mono tabular-nums">{show(c.agreement)}</dd>
      </div>
      <div>
        <dt className="break-words text-xs text-muted-foreground">Majority prediction agreement</dt>
        <dd className="font-mono tabular-nums">{show(c.majority_prediction_agreement)}</dd>
      </div>
      <div>
        <dt className="break-words text-xs text-muted-foreground">Gap recovery</dt>
        <dd className="break-words font-mono tabular-nums">
          {c.gap_recovery_undefined ? "undefined" : show(c.gap_recovery)}
          {c.meets_recovery_threshold == null ? null : (
            <Badge variant={c.meets_recovery_threshold ? "secondary" : "destructive"} className="ml-2">
              {c.meets_recovery_threshold ? "Meets threshold" : "Below threshold"}
            </Badge>
          )}
        </dd>
      </div>
      {belowTarget ? (
        <div className="col-span-full flex flex-wrap items-center gap-2 text-sm">
          <Badge variant="destructive">below target</Badge>
          <span className="font-mono tabular-nums">
            {pct(c.gap_recovery!)} of {pct(c.recovery_threshold)} target
          </span>
          <span className="text-xs text-muted-foreground">
            Holdout agreement <span className="font-mono tabular-nums">{show(c.agreement)}</span>
          </span>
        </div>
      ) : null}
      {c.gap_recovery_undefined ? (
        <p className="col-span-full text-xs text-muted-foreground">
          No baseline-to-degraded gap, so Gap recovery is undefined.
        </p>
      ) : null}
    </dl>
  );
}

export function DistillationComparison({ distillation }: { distillation?: Distillation | null }) {
  if (!distillation) return null;
  return (
    <div aria-label="Distillation comparison" className="grid grid-cols-2 gap-3 text-sm">
      {(["soft", "hard"] as const).map((mode) => (
        <dl key={mode}>
          <dt className="text-xs font-medium capitalize text-muted-foreground">{mode} student</dt>
          <dd className="font-mono tabular-nums">Agreement {distillation[mode].agreement.toFixed(4)}</dd>
          <dd className="font-mono tabular-nums">Macro-F1 {distillation[mode].macro_f1.toFixed(4)}</dd>
        </dl>
      ))}
    </div>
  );
}
function RepairComparison({ repairs }: { repairs: Repair[] }) {
  if (repairs.length === 0) return null;
  return (
    <div aria-label="Repair comparison" className="grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-3 text-sm">
      {repairs.map((r) => (
        <dl key={r.stage} data-repair={r.stage} className="flex flex-col gap-1">
          <dt className="font-medium capitalize">{r.stage}</dt>
          <dd className="text-xs text-muted-foreground">
            Start revision <span className="font-mono">{r.started_from_revision_id ?? "n/a"}</span>
          </dd>
          <dd className="text-xs text-muted-foreground">
            Evaluated rows <span className="font-mono tabular-nums">{r.evaluated_rows}</span>
          </dd>
          <dd className="text-xs text-muted-foreground">
            Time to recover (injection → run_completed){" "}
            <span className="font-mono tabular-nums">
              {r.time_to_recover_s == null ? "n/a" : `${r.time_to_recover_s.toFixed(1)} s`}
            </span>
          </dd>
          {r.includes_transplant ? <dd className="text-xs">includes transplant stage</dd> : null}
        </dl>
      ))}
    </div>
  );
}

function HeldOutExamples() {
  const ex: Examples | null = useGraphStore((s) => s.examples);
  if (!ex || ex.examples.length === 0) return null;
  return (
    <div className="flex flex-col gap-1">
      <p className="text-xs text-muted-foreground">
        Held-out examples: seed <span className="font-mono">{ex.seed}</span>, holdout fraction{" "}
        <span className="font-mono">{ex.holdout_fraction}</span>, holdout rows{" "}
        <span className="font-mono">{ex.holdout_rows}</span>, student{" "}
        <span className="font-mono">{ex.student.organ_id} v{ex.student.version}</span>
      </p>
      <table aria-label="Held-out examples" className="w-full text-left text-xs">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="py-1 font-normal">Rule</th>
            <th scope="col" className="py-1 font-normal">Row</th>
            <th scope="col" className="py-1 font-normal">Class</th>
            <th scope="col" className="py-1 text-right font-normal">Original</th>
            <th scope="col" className="py-1 text-right font-normal">Student</th>
          </tr>
        </thead>
        <tbody>
          {ex.examples.flatMap((e) =>
            ex.class_order.map((cls, i) => (
              <tr key={`${e.rule}-${e.row_index}-${cls}`} className="border-t border-border">
                <td className="py-0.5">{i === 0 ? e.rule : ""}</td>
                <td className="py-0.5 font-mono">{i === 0 ? e.row_index : ""}</td>
                <td className="py-0.5">{cls}</td>
                <td className="py-0.5 text-right font-mono tabular-nums">{formatMetric(e.original_proba[i])}</td>
                <td className="py-0.5 text-right font-mono tabular-nums">{formatMetric(e.student_proba[i])}</td>
              </tr>
            )),
          )}
        </tbody>
      </table>
    </div>
  );
}
