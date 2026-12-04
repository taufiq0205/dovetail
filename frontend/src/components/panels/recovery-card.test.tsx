import userEvent from "@testing-library/user-event";
import { render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Comparison, VitalSigns } from "@/lib/types";
import { recoveryGuide } from "@/lib/guide";
import { RecoveryCard } from "./recovery-card";

const vitals: VitalSigns = {
  primary_metric: 0.9123,
  mean_confidence: 0.8456,
  total_latency_ms: 12.34,
  per_node_latency_ms: { organ: 10 },
  completed_predictions: 30,
  peak_memory_bytes: 5 * 1024 ** 2,
};

const row = (stage: string, primary_metric: number) => ({
  stage,
  revision_id: `rev-${stage}`,
  primary_metric,
  total_latency_ms: 1,
  completed_predictions: 30,
});

// Baseline, degraded and transplanted ran; reconstructed did not. Delta = 0.8 - 0.9.
const comparison: Comparison = {
  rows: [row("baseline", 0.9), row("degraded", 0.5), row("transplanted", 0.8)],
  test_rows: 30,
  recovery_threshold: 0.7,
  repairs: [],
  majority_class_baseline: 0.3333,
  beats_majority: true,
};

const stageItem = (container: HTMLElement, stage: string) =>
  container.querySelector(`li[data-stage="${stage}"]`) as HTMLElement;

describe("RecoveryCard details", () => {
  it("expands and collapses with aria-expanded (R7.4)", async () => {
    render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    const button = screen.getByRole("button", { name: "Details" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Run comparison")).not.toBeInTheDocument();
    await userEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Run comparison")).toBeInTheDocument();
    await userEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Run comparison")).not.toBeInTheDocument();
  });

  it("shows comparison rows, majority baseline and the beats-majority badge (R7.5, R7.6)", async () => {
    render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    await userEvent.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getByText("rev-baseline")).toBeInTheDocument();
    expect(screen.getByText("rev-transplanted")).toBeInTheDocument();
    expect(screen.getByText("Not run yet")).toBeInTheDocument();
    expect(screen.getByText("Baseline beats majority class")).toBeInTheDocument();
    // Majority baseline appears in the comparison header and the vitals label.
    expect(screen.getAllByText("0.3333").length).toBeGreaterThan(0);
  });

  it("shows every Vital_Signs field (R7.7)", async () => {
    render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    await userEvent.click(screen.getByRole("button", { name: "Details" }));
    const list = within(screen.getByLabelText("Vital signs"));
    expect(list.getByText("Primary metric (majority 0.3333)")).toBeInTheDocument();
    expect(list.getByText("0.9123")).toBeInTheDocument();
    expect(list.getByText("Mean confidence")).toBeInTheDocument();
    expect(list.getByText("0.8456")).toBeInTheDocument();
    expect(list.getByText("Total latency")).toBeInTheDocument();
    expect(list.getByText("12.3 ms")).toBeInTheDocument();
    expect(list.getByText("Rows completed")).toBeInTheDocument();
    expect(list.getByText("30")).toBeInTheDocument();
    expect(list.getByText("Peak memory")).toBeInTheDocument();
    expect(list.getByText("5.0 MB")).toBeInTheDocument();
  });

  it("shows placeholders before any run (R7.8)", async () => {
    render(<RecoveryCard comparison={null} vitalSigns={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Details" }));
    const list = within(screen.getByLabelText("Vital signs"));
    expect(list.getByText("Primary metric")).toBeInTheDocument();
    expect(list.getAllByText("—")).toHaveLength(5);
  });
});

describe("RecoveryCard motion", () => {
  const original = window.matchMedia;
  afterEach(() => {
    window.matchMedia = original;
    vi.restoreAllMocks();
  });

  it("shows final text at once and never calls requestAnimationFrame under reduced motion (R11.10)", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame");
    const { container } = render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    expect(stageItem(container, "transplanted")).toHaveTextContent("0.8000");
    expect(screen.getByText(/vs baseline/)).toHaveTextContent("−0.1000 vs baseline");
    // Recharts schedules its own frames; only CountUp's `tick` callback matters here.
    expect(raf.mock.calls.filter(([cb]) => cb.name === "tick")).toHaveLength(0);
  });

  it("counts up from 0.000 to the final value when motion is allowed (R11.8)", async () => {
    window.matchMedia = ((query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    })) as unknown as typeof window.matchMedia;
    const { container } = render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    const item = stageItem(container, "transplanted");
    expect(item).toHaveTextContent("0.0000");
    await waitFor(() => expect(item).toHaveTextContent("0.8000"), { timeout: 3000 });
  });

  it("draws staggered fills only for ran stages, primary on the latest (R11.9)", () => {
    const { container } = render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    const fill = (stage: string) => stageItem(container, stage).querySelector(".l-grow") as HTMLElement | null;
    ["baseline", "degraded", "transplanted"].forEach((stage, i) => {
      const el = fill(stage)!;
      expect(el).toHaveClass("w-full");
      expect(el.style.animationDelay).toBe(`${i * 150}ms`);
      expect(el.classList.contains("bg-primary")).toBe(stage === "transplanted");
    });
    expect(fill("reconstructed")).toBeNull();
  });
});

// Bug condition exploration (recovery-card-overlap-fix, task 2).
// Encodes the FIXED behavior, so it FAILS on unfixed code. Validates: Requirements 2.1, 2.2, 2.3, 2.4
describe("RecoveryCard expanded layout (bug condition)", () => {
  const run = (stage: string, revision_id: string, primary_metric: number) => ({
    stage,
    revision_id,
    primary_metric,
    total_latency_ms: 1,
    completed_predictions: 30,
  });
  const exampleRun: Comparison = {
    rows: [
      run("baseline", "rev-b", 0.932),
      run("degraded", "rev-d", 0.929),
      run("transplanted", "rev-t", 0.93),
      run("reconstructed", "rev-r", 0.93),
    ],
    test_rows: 30,
    recovery_threshold: 0.7,
    repairs: [],
    majority_class_baseline: 0.058,
    beats_majority: true,
    agreement: 0.97,
    majority_prediction_agreement: 0.5,
    gap_recovery: 0.9,
    meets_recovery_threshold: true,
  };

  const renderExpanded = async () => {
    const view = render(<RecoveryCard comparison={exampleRun} vitalSigns={vitals} />);
    await userEvent.click(screen.getByRole("button", { name: "Details" }));
    return view;
  };

  it("shows readable reconstruction labels, not raw snake_case keys (2.1)", async () => {
    await renderExpanded();
    expect(screen.getByText("Majority prediction agreement")).toBeInTheDocument();
    expect(screen.getByText("Gap recovery")).toBeInTheDocument();
    expect(screen.queryByText("Majority_Prediction_Agreement")).not.toBeInTheDocument();
    expect(screen.queryByText("Gap_Recovery")).not.toBeInTheDocument();
  });

  it("does not place the Majority reference label at insideTopRight (2.2)", async () => {
    const { container } = await renderExpanded();
    const label = Array.from(container.querySelectorAll("text")).find((t) => t.textContent === "Majority 0.0580");
    expect(label).toBeDefined();
    // insideTopRight right-aligns the text against the line, over the y-axis category labels.
    expect(label!.getAttribute("text-anchor")).not.toBe("end");
  });

  it("lays out vital signs without a single non-wrapping flex row (2.3)", async () => {
    await renderExpanded();
    const dl = screen.getByLabelText("Vital signs");
    const cls = dl.className.split(/\s+/);
    expect(cls.includes("flex") && !cls.includes("flex-wrap")).toBe(false);
    const list = within(dl);
    [
      "Primary metric (majority 0.0580)",
      "Mean confidence",
      "Total latency",
      "Rows completed",
      "Peak memory",
      "0.9123",
      "0.8456",
      "12.3 ms",
      "30",
      "5.0 MB",
    ].forEach((text) => expect(list.getByText(text)).toBeInTheDocument());
  });

  it("sizes the sparkline to its container with CSS, not a measured pixel width (2.4)", async () => {
    await renderExpanded();
    const svg = screen.getByRole("img", { name: "Primary metric by stage" }).querySelector("svg")!;
    expect(svg.closest(".recharts-wrapper")).toHaveStyle({ width: "100%" });
  });
  it("describes the card with the run's recovery target, not a hardcoded one", () => {
    const { rerender } = render(<RecoveryCard comparison={comparison} vitalSigns={vitals} />);
    expect(screen.getByText(recoveryGuide(0.7))).toHaveTextContent("70% target");
    rerender(<RecoveryCard comparison={{ ...comparison, recovery_threshold: 0.85 }} vitalSigns={vitals} />);
    expect(screen.getByText(recoveryGuide(0.85))).toHaveTextContent("85% target");
    rerender(<RecoveryCard comparison={null} vitalSigns={null} />);
    expect(screen.getByText(recoveryGuide(null))).not.toHaveTextContent("target");
  });
});
