import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { VitalSigns } from "@/lib/types";
import { TopBar, type TopBarProps } from "./top-bar";

const vitals: VitalSigns = {
  primary_metric: 0.9123,
  mean_confidence: 0.8456,
  total_latency_ms: 12.34,
  per_node_latency_ms: { organ: 10 },
  completed_predictions: 30,
  peak_memory_bytes: 5 * 1024 ** 2,
};

const props: TopBarProps = {
  activeRevisionId: "rev-2",
  lastWorkingRevisionId: "rev-1",
  connection: "open",
  vitalSigns: vitals,
  majorityBaseline: 0.3333,
  onSubmit: () => {},
  onRun: () => {},
  onRollback: () => {},
  pending: false,
};

describe("TopBar", () => {
  it("shows every Vital_Signs field with the majority baseline (R6.5, R15.4, R16.6)", () => {
    render(<TopBar {...props} />);
    const list = within(screen.getByLabelText("Vital signs"));
    expect(list.getByText("Primary metric (majority 0.333)")).toBeInTheDocument();
    expect(list.getByText("0.912")).toBeInTheDocument();
    expect(list.getByText("Mean confidence")).toBeInTheDocument();
    expect(list.getByText("0.846")).toBeInTheDocument();
    expect(list.getByText("Total latency")).toBeInTheDocument();
    expect(list.getByText("12.3 ms")).toBeInTheDocument();
    expect(list.getByText("Rows completed")).toBeInTheDocument();
    expect(list.getByText("30")).toBeInTheDocument();
    expect(list.getByText("Peak memory")).toBeInTheDocument();
    expect(list.getByText("5.0 MB")).toBeInTheDocument();
    expect(screen.getByText("rev-2")).toBeInTheDocument();
    expect(screen.getByText("rev-1")).toBeInTheDocument();
  });

  it("shows placeholders before any run", () => {
    render(<TopBar {...props} vitalSigns={null} majorityBaseline={null} />);
    const list = within(screen.getByLabelText("Vital signs"));
    expect(list.getByText("Primary metric")).toBeInTheDocument();
    expect(list.getAllByText("—")).toHaveLength(5);
  });
});
