import userEvent from "@testing-library/user-event";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Comparison, RunComparisonRow, VitalSigns } from "@/lib/types";
import { RunComparison, STAGES, formatMetric } from "./event-panel";
import { RecoveryCard } from "./recovery-card";

// Preservation (recovery-card-overlap-fix, task 3). Passes on UNFIXED code and must keep passing.
// Asserts values and structure, never the label text that the fix renames.
// fast-check is not installed, so cases come from a seeded PRNG (deterministic, table-style).
// Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5

afterEach(cleanup);

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 2 ** 32;
  };
}
const pick = <T,>(r: () => number, xs: T[]) => xs[Math.floor(r() * xs.length)];
const metric = (r: () => number) => Math.round(r() * 1000) / 1000;

const row = (stage: string, primary_metric: number | null): RunComparisonRow => ({
  stage,
  revision_id: `rev-${stage}`,
  primary_metric,
  total_latency_ms: 2.5,
  completed_predictions: 30,
});

const fullRows = [row("baseline", 0.9), row("degraded", 0.5), row("transplanted", 0.8), row("reconstructed", 0.85)];

const base: Comparison = { rows: fullRows, test_rows: 30, recovery_threshold: 0.7, repairs: [], majority_class_baseline: 0.25, beats_majority: true };

const metricDds = () => Array.from(screen.getByLabelText("Reconstruction metrics").querySelectorAll("dd"));
const show = (v: number | null | undefined) => (v == null ? "n/a" : v.toFixed(4));

describe("reconstruction metric values (3.1)", () => {
  const r = rng(1);
  const cases = Array.from({ length: 40 }, () => ({
    agreement: pick(r, [null, undefined, metric(r)]),
    majority_prediction_agreement: pick(r, [null, undefined, metric(r)]),
    gap_recovery: pick(r, [null, undefined, metric(r)]),
    gap_recovery_undefined: pick(r, [true, false, undefined]),
    meets_recovery_threshold: pick(r, [true, false, null, undefined]),
  }));

  it.each(cases.map((c, i) => [i, c] as const))("case %i renders formatter output", (_i, c) => {
    const comparison: Comparison = { ...base, ...c };
    render(<RunComparison comparison={comparison} />);
    const hasAny =
      c.agreement != null || c.majority_prediction_agreement != null || c.gap_recovery != null || !!c.gap_recovery_undefined;
    if (!hasAny) {
      expect(screen.queryByLabelText("Reconstruction metrics")).not.toBeInTheDocument();
      return;
    }
    const [agreement, majority, gap] = metricDds();
    expect(agreement).toHaveTextContent(new RegExp(`^${show(c.agreement)}$`));
    expect(majority).toHaveTextContent(new RegExp(`^${show(c.majority_prediction_agreement)}$`));
    const gapText = c.gap_recovery_undefined ? "undefined" : show(c.gap_recovery);
    expect(gap.firstChild?.textContent).toBe(gapText);
    const badge = c.meets_recovery_threshold == null ? "" : c.meets_recovery_threshold ? "Meets threshold" : "Below threshold";
    expect(gap.textContent).toBe(gapText + badge);
    expect(screen.queryByText("Meets threshold")).toBe(c.meets_recovery_threshold === true ? gap.querySelector("*") : null);
    // The explanatory sentence appears only when gap recovery is undefined.
    const sentence = screen.queryByText(/No baseline-to-degraded gap/);
    expect(sentence !== null).toBe(!!c.gap_recovery_undefined);
  });

  it("shows n/a for missing metrics, undefined, and the threshold badges", () => {
    render(
      <RunComparison
        comparison={{ ...base, agreement: 0.5, majority_prediction_agreement: null, gap_recovery_undefined: true, meets_recovery_threshold: false }}
      />,
    );
    const [a, m, g] = metricDds();
    expect(a).toHaveTextContent("0.5000");
    expect(m).toHaveTextContent("n/a");
    expect(g).toHaveTextContent("undefined");
    expect(within(g).getByText("Below threshold")).toBeInTheDocument();
  });
});

describe("vital signs values (3.1)", () => {
  const r = rng(2);
  const cases: (VitalSigns | null)[] = [
    null,
    ...Array.from({ length: 25 }, () => ({
      primary_metric: pick(r, [null, metric(r)]) as number | null,
      mean_confidence: metric(r),
      total_latency_ms: Math.round(r() * 100000) / 100,
      per_node_latency_ms: {},
      completed_predictions: Math.floor(r() * 100000),
      peak_memory_bytes: Math.floor(r() * 4 * 1024 ** 3),
    })),
  ];

  it.each(cases.map((v, i) => [i, v] as const))("case %i shows every value in full", async (_i, v) => {
    const majority = 0.1;
    render(<RecoveryCard comparison={{ ...base, majority_class_baseline: majority }} vitalSigns={v} />);
    await userEvent.click(screen.getByRole("button", { name: "Details" }));
    const values = Array.from(screen.getByLabelText("Vital signs").querySelectorAll("dd")).map((d) => d.textContent);
    const expected = v
      ? [
          v.primary_metric == null ? "—" : formatMetric(v.primary_metric),
          formatMetric(v.mean_confidence),
          `${v.total_latency_ms.toFixed(1)} ms`,
          String(v.completed_predictions),
          `${(v.peak_memory_bytes / 1024 ** 2).toFixed(1)} MB`,
        ]
      : Array(5).fill("—");
    expect(values).toEqual(expected);
    expect(screen.getByLabelText("Vital signs").querySelectorAll("dt")).toHaveLength(5);
  });
});

describe("RunComparison chart and table (3.4, 3.5)", () => {
  const r = rng(3);
  const cases = Array.from({ length: 20 }, () => {
    const rows = STAGES.flatMap((s) => {
      const k = r();
      return k < 0.3 ? [] : [row(s, k < 0.45 ? null : metric(r))];
    });
    return { rows, majority: pick(r, [null, metric(r)]) as number | null };
  });

  it.each(cases.map((c, i) => [i, c] as const))("subset %i renders at fixed size without error", (_i, c) => {
    const comparison = { rows: c.rows, majority_class_baseline: c.majority, beats_majority: null } as unknown as Comparison;
    const { container } = render(<RunComparison comparison={comparison} />);
    const withMetric = c.rows.filter((x) => x.primary_metric != null);
    const svg = container.querySelector('[role="img"] svg');
    if (withMetric.length === 0) {
      expect(svg).toBeNull();
      expect(screen.getByText("Run the baseline on the test split to start the comparison.")).toBeInTheDocument();
    } else {
      expect(svg?.getAttribute("width")).toBe("440");
    }
    // Table: one row per stage; ran stages show revision, others "Not run yet".
    for (const s of STAGES) {
      const tr = container.querySelector(`tr[data-stage="${s}"]`) as HTMLElement;
      const ran = c.rows.find((x) => x.stage === s);
      if (!ran) expect(tr).toHaveTextContent("Not run yet");
      else {
        expect(tr).toHaveTextContent(`rev-${s}`);
        expect(tr).toHaveTextContent(ran.primary_metric == null ? "n/a" : formatMetric(ran.primary_metric));
      }
    }
    if (c.majority == null) expect(screen.getByText("Primary metric on the test split")).toBeInTheDocument();
    else expect(screen.getByText(/Majority-class baseline/)).toHaveTextContent(formatMetric(c.majority));
  });

  it("shows the majority description and beats-majority badge states", () => {
    const { rerender } = render(<RunComparison comparison={{ ...base, beats_majority: false }} />);
    expect(screen.getByText("Baseline does not beat majority class")).toBeInTheDocument();
    rerender(<RunComparison comparison={{ ...base, beats_majority: true }} />);
    expect(screen.getByText("Baseline beats majority class")).toBeInTheDocument();
    rerender(<RunComparison comparison={null} />);
    expect(screen.getByText("Primary metric on the test split")).toBeInTheDocument();
    STAGES.forEach((s) => expect(screen.getByText(s)).toBeInTheDocument());
  });
});

describe("RecoveryCard collapsed and empty renders (3.2, 3.3)", () => {
  const vit: VitalSigns = {
    primary_metric: 0.9,
    mean_confidence: 0.8,
    total_latency_ms: 1,
    per_node_latency_ms: {},
    completed_predictions: 3,
    peak_memory_bytes: 1024 ** 2,
  };

  it("collapsed card keeps delta, four stage tiles, and no details", () => {
    const { container } = render(<RecoveryCard comparison={base} vitalSigns={vit} />);
    expect(screen.getByText(/vs baseline/)).toHaveTextContent("−0.0500 vs baseline"); // 0.85 - 0.9
    const tiles = Array.from(container.querySelectorAll("li[data-stage]"));
    expect(tiles.map((t) => t.getAttribute("data-stage"))).toEqual([...STAGES]);
    expect(tiles.map((t) => t.querySelector("span.font-mono")?.textContent)).toEqual(["0.9000", "0.5000", "0.8000", "0.8500"]);
    expect(container.querySelector("#recovery-details")).toBeNull();
    expect(screen.queryByLabelText("Vital signs")).not.toBeInTheDocument();
  });

  it("missing stages show a placeholder tile", () => {
    const { container } = render(
      <RecoveryCard comparison={{ ...base, rows: [row("baseline", 0.9), row("degraded", 0.5)] }} vitalSigns={null} />,
    );
    const tile = container.querySelector('li[data-stage="transplanted"] span.font-mono');
    expect(tile).toHaveTextContent("—");
    expect(screen.getByText(/vs baseline/)).toHaveTextContent("−0.4000 vs baseline");
  });

  it("empty state shows the start message and no delta or tiles", () => {
    const { container } = render(<RecoveryCard comparison={null} vitalSigns={null} />);
    expect(screen.getByText("Run the baseline on the test split to start the comparison.")).toBeInTheDocument();
    expect(screen.queryByText(/vs baseline/)).not.toBeInTheDocument();
    expect(container.querySelectorAll("li[data-stage]")).toHaveLength(0);
  });

  it("Details toggle keeps aria-expanded and aria-controls, and the panel id matches", async () => {
    const { container } = render(<RecoveryCard comparison={base} vitalSigns={vit} />);
    const btn = screen.getByRole("button", { name: "Details" });
    expect(btn).toHaveAttribute("aria-controls", "recovery-details");
    expect(btn).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(btn);
    expect(btn).toHaveAttribute("aria-expanded", "true");
    expect(container.querySelector("#recovery-details")).not.toBeNull();
    expect(container.querySelector("#recovery-details")).toContainElement(screen.getByLabelText("Vital signs"));
  });
});
