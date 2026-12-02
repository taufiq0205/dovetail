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
import { stateColors, theme } from "@/lib/theme";
import type { Comparison, RunComparisonRow, RunEvent } from "@/lib/types";

export const STAGES = ["baseline", "degraded", "transplanted", "reconstructed"] as const;

const CHART_WIDTH = 440;
const CHART_HEIGHT = 160;

export const formatMetric = (value: number) => value.toFixed(3);

function formatTime(timestamp: string) {
  const date = new Date(timestamp);
  return Number.isNaN(date.getTime())
    ? timestamp
    : date.toLocaleTimeString("en-GB", { hour12: false });
}

export interface EventPanelProps {
  events: RunEvent[];
  comparison: Comparison | null;
}

export function EventPanel({ events, comparison }: EventPanelProps) {
  return (
    <div className="grid h-full min-h-0 grid-cols-1 gap-3 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <EventLog events={events} />
      <RunComparison comparison={comparison} />
    </div>
  );
}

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
              <ComparisonRow key={stage} stage={stage} row={byStage.get(stage)} />
            ))}
          </tbody>
        </table>
        <ReconstructionMetrics comparison={comparison} />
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
              margin={{ top: 4, right: 48, bottom: 4, left: 8 }}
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
                    position: "insideTopRight",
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

function ComparisonRow({ stage, row }: { stage: string; row?: RunComparisonRow }) {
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
            {row.completed_predictions}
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
  return (
    <dl aria-label="Reconstruction metrics" className="grid grid-cols-3 gap-2 text-sm">
      <div>
        <dt className="text-xs text-muted-foreground">Agreement</dt>
        <dd className="font-mono tabular-nums">{show(c.agreement)}</dd>
      </div>
      <div>
        <dt className="text-xs text-muted-foreground">Majority_Prediction_Agreement</dt>
        <dd className="font-mono tabular-nums">{show(c.majority_prediction_agreement)}</dd>
      </div>
      <div>
        <dt className="text-xs text-muted-foreground">Gap_Recovery</dt>
        <dd className="font-mono tabular-nums">
          {c.gap_recovery_undefined ? "undefined" : show(c.gap_recovery)}
          {c.meets_recovery_threshold == null ? null : (
            <Badge variant={c.meets_recovery_threshold ? "secondary" : "destructive"} className="ml-2">
              {c.meets_recovery_threshold ? "Meets threshold" : "Below threshold"}
            </Badge>
          )}
        </dd>
      </div>
      {c.gap_recovery_undefined ? (
        <p className="col-span-3 text-xs text-muted-foreground">
          No baseline-to-degraded gap, so Gap_Recovery is undefined.
        </p>
      ) : null}
    </dl>
  );
}
