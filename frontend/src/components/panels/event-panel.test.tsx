import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useGraphStore } from "@/lib/store";
import type { Comparison, Examples, RunEvent } from "@/lib/types";
import { EVENT_LOG_GUIDE } from "@/lib/guide";
import { EventLog, RunComparison } from "./event-panel";

const comparison: Comparison = {
  rows: [
    {
      stage: "baseline",
      revision_id: "rev-1",
      primary_metric: 0.9333,
      total_latency_ms: 4.56,
      completed_predictions: 30,
    },
    {
      stage: "degraded",
      revision_id: "rev-2",
      primary_metric: 0.5,
      total_latency_ms: 3.21,
      completed_predictions: 30,
    },
  ],
  test_rows: 30,
  recovery_threshold: 0.7,
  repairs: [],
  majority_class_baseline: 0.3333,
  beats_majority: true,
};

const events: RunEvent[] = [
  {
    event_type: "run_started",
    revision_id: "rev-1",
    run_id: "run-1",
    node_ids: ["organ-1"],
    timestamp: "2026-01-01T10:00:00Z",
    payload: {},
  },
];

const row = (stage: string) => document.querySelector(`tr[data-stage="${stage}"]`)!;

describe("EventLog and RunComparison", () => {
  it("shows the description and keeps the event count", () => {
    render(<EventLog events={events} />);
    expect(screen.getByText(EVENT_LOG_GUIDE)).toBeInTheDocument();
    expect(screen.getByText(`${events.length} events`)).toBeInTheDocument();
  });
  it("renders comparison rows with numeric values as text (R15.2, R15.3, R15.4)", () => {
    render(<><EventLog events={events} /><RunComparison comparison={comparison} /></>);
    expect(row("baseline")).toHaveTextContent(/rev-1\s*0\.9333\s*4\.6\s*30/);
    expect(row("degraded")).toHaveTextContent(/rev-2\s*0\.5000\s*3\.2\s*30/);
    expect(row("transplanted")).toHaveTextContent("Not run yet");
    expect(row("reconstructed")).toHaveTextContent("Not run yet");
    expect(screen.getByText("0.3333")).toBeInTheDocument();
    expect(screen.getByText("Baseline beats majority class")).toBeInTheDocument();
    expect(screen.getByText("run_started")).toBeInTheDocument();
  });

  it("renders the chart with one bar per stage that has a metric", () => {
    render(<><EventLog events={[]} /><RunComparison comparison={comparison} /></>);
    const chart = screen.getByRole("img", { name: /Primary metric by stage/ });
    expect(chart.querySelectorAll(".recharts-bar-rectangle")).toHaveLength(2);
  });

  it("shows empty states without a comparison", () => {
    render(<><EventLog events={[]} /><RunComparison comparison={null} /></>);
    expect(screen.getByText(/Run the baseline on the test split/)).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });

  it("shows Agreement, Majority prediction agreement and Gap recovery (R15.3)", () => {
    render(
      <RunComparison
        comparison={{ ...comparison, agreement: 0.9, majority_prediction_agreement: 0.4, gap_recovery: 0.75 }}
      />,
    );
    const m = within(screen.getByLabelText("Reconstruction metrics"));
    expect(m.getByText("Agreement").nextSibling).toHaveTextContent("0.9000");
    expect(m.getByText("Majority prediction agreement").nextSibling).toHaveTextContent("0.4000");
    expect(m.getByText("Gap recovery").nextSibling).toHaveTextContent("0.7500");
  });

  it("explains an undefined Gap recovery (R15.3)", () => {
    render(<><EventLog events={[]} /><RunComparison comparison={{ ...comparison, gap_recovery_undefined: true }} /></>);
    const m = screen.getByLabelText("Reconstruction metrics");
    expect(within(m).getByText("Gap recovery").nextSibling).toHaveTextContent("undefined");
    expect(screen.getByText(/Gap recovery is undefined/)).toBeInTheDocument();
  });
  it("shows demo step entries with revision and metric, and a dash for null (R19.3)", () => {
    const demo = (step: string, primary_metric: number | null, revision_id: string): RunEvent => ({
      event_type: "demo_step",
      revision_id,
      run_id: null,
      node_ids: [],
      timestamp: "2026-01-01T10:00:00Z",
      payload: { step, primary_metric, revision_id, detail: null },
    });
    render(<><EventLog events={[demo("baseline", 0.9333, "rev-1"), demo("failure", null, "rev-2")]} /><RunComparison comparison={null} /></>);
    const items = within(screen.getByRole("list", { name: "Run events" })).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Step failure, revision rev-2, primary metric —");
    expect(items[1]).toHaveTextContent("Step baseline, revision rev-1, primary metric 0.9333");
  });
  it("shows a failed demo check with measured value and threshold (R19.3)", () => {
    const failed: RunEvent = {
      event_type: "demo_check_failed",
      revision_id: "",
      run_id: null,
      node_ids: [],
      timestamp: "2026-01-01T10:00:00Z",
      payload: { step: "fallback", measured: 0.512, threshold: 0.6 },
    };
    render(<><EventLog events={[failed]} /><RunComparison comparison={null} /></>);
    expect(screen.getByRole("listitem")).toHaveTextContent("Check failed at fallback: measured 0.5120, threshold 0.6000");
  });
});

describe("RunComparison acceptance: same start, below target, provenance", () => {
  const full: Comparison = {
    ...comparison,
    test_rows: 2722,
    rows: comparison.rows.map((r) => ({ ...r, completed_predictions: 2722 })),
    agreement: 0.8123,
    gap_recovery: 0.328,
    recovery_threshold: 0.7,
    meets_recovery_threshold: false,
    repairs: [
      { stage: "transplant", started_from_revision_id: "rev-2", evaluated_rows: 2722, failure_injected_at: "a", recovered_at: "b", time_to_recover_s: 4.2, includes_transplant: true },
      { stage: "reconstruct", started_from_revision_id: "rev-2", evaluated_rows: 2722, failure_injected_at: "a", recovered_at: "c", time_to_recover_s: 9.6, includes_transplant: false },
    ],
  };
  const examples: Examples = {
    seed: 42,
    holdout_fraction: 0.2,
    holdout_rows: 123,
    student: { organ_id: "student", version: 1 },
    failed: { organ_id: "orig", version: 1 },
    class_order: ["a", "b"],
    missing_rules: [],
    examples: [
      { rule: "uncertain", row_index: 7, recorded_class: "a", student_class: "a", original_proba: [0.91234, 0.08766], student_proba: [0.5, 0.5] },
    ],
  };

  afterEach(() => useGraphStore.setState({ examples: null }));

  it("shows 2722 / 2722, repair columns, below-target and the examples table", () => {
    useGraphStore.setState({ examples: examples });
    render(<RunComparison comparison={full} />);
    expect(row("baseline")).toHaveTextContent("2722 / 2722");

    const repairs = within(screen.getByLabelText("Repair comparison"));
    expect(repairs.getAllByText("rev-2")).toHaveLength(2);
    expect(repairs.getAllByText(/Time to recover/)).toHaveLength(2);
    expect(repairs.getAllByText("includes transplant stage")).toHaveLength(1);

    expect(screen.getByText("32.8% of 70% target")).toBeInTheDocument();
    expect(screen.getByText("below target")).toBeInTheDocument();
    expect(screen.getByText(/Holdout agreement/)).toHaveTextContent("0.8123");

    expect(screen.getByText(/Held-out examples: seed/)).toHaveTextContent("seed 42");
    expect(screen.getByText(/Held-out examples: seed/)).toHaveTextContent("holdout rows 123");
    const table = within(screen.getByRole("table", { name: "Held-out examples" }));
    expect(table.getByText("0.9123")).toBeInTheDocument();
    expect(table.getByText("0.0877")).toBeInTheDocument();
  });
});
