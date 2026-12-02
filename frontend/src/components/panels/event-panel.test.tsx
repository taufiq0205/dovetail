import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Comparison, RunEvent } from "@/lib/types";
import { EventLog, RunComparison } from "./event-panel";
import type { Comparison, RunEvent } from "@/lib/types";

// Test-local stand-in for the removed EventPanel wrapper; task 9 reworks these tests.
const EventPanel = ({ events, comparison }: { events: RunEvent[]; comparison: Comparison | null }) => (
  <>
    <EventLog events={events} />
    <RunComparison comparison={comparison} />
  </>
);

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

describe("EventPanel", () => {
  it("renders comparison rows with numeric values as text (R15.2, R15.3, R15.4)", () => {
    render(<EventPanel events={events} comparison={comparison} />);
    expect(row("baseline")).toHaveTextContent(/rev-1\s*0\.933\s*4\.6\s*30/);
    expect(row("degraded")).toHaveTextContent(/rev-2\s*0\.500\s*3\.2\s*30/);
    expect(row("transplanted")).toHaveTextContent("Not run yet");
    expect(row("reconstructed")).toHaveTextContent("Not run yet");
    expect(screen.getByText("0.333")).toBeInTheDocument();
    expect(screen.getByText("Baseline beats majority class")).toBeInTheDocument();
    expect(screen.getByText("run_started")).toBeInTheDocument();
  });

  it("renders the chart with one bar per stage that has a metric", () => {
    render(<EventPanel events={[]} comparison={comparison} />);
    const chart = screen.getByRole("img", { name: /Primary metric by stage/ });
    expect(chart.querySelectorAll(".recharts-bar-rectangle")).toHaveLength(2);
  });

  it("shows empty states without a comparison", () => {
    render(<EventPanel events={[]} comparison={null} />);
    expect(screen.getByText(/Run the baseline on the test split/)).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });

  it("shows Agreement, Majority_Prediction_Agreement and Gap_Recovery (R15.3)", () => {
    render(
      <EventPanel
        events={[]}
        comparison={{ ...comparison, agreement: 0.9, majority_prediction_agreement: 0.4, gap_recovery: 0.75 }}
      />,
    );
    const m = within(screen.getByLabelText("Reconstruction metrics"));
    expect(m.getByText("Agreement").nextSibling).toHaveTextContent("0.900");
    expect(m.getByText("Majority_Prediction_Agreement").nextSibling).toHaveTextContent("0.400");
    expect(m.getByText("Gap_Recovery").nextSibling).toHaveTextContent("0.750");
  });

  it("explains an undefined Gap_Recovery (R15.3)", () => {
    render(<EventPanel events={[]} comparison={{ ...comparison, gap_recovery_undefined: true }} />);
    const m = screen.getByLabelText("Reconstruction metrics");
    expect(within(m).getByText("Gap_Recovery").nextSibling).toHaveTextContent("undefined");
    expect(screen.getByText(/Gap_Recovery is undefined/)).toBeInTheDocument();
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
    render(<EventPanel events={[demo("baseline", 0.9333, "rev-1"), demo("failure", null, "rev-2")]} comparison={null} />);
    const items = within(screen.getByRole("list", { name: "Run events" })).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Step failure, revision rev-2, primary metric —");
    expect(items[1]).toHaveTextContent("Step baseline, revision rev-1, primary metric 0.933");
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
    render(<EventPanel events={[failed]} comparison={null} />);
    expect(screen.getByRole("listitem")).toHaveTextContent("Check failed at fallback: measured 0.512, threshold 0.600");
  });
});
