import { act, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EditorPresenterNotes } from "@/components/editor";
import { PRESENTER_INTRO, PRESENTER_NOTES } from "@/lib/guide";
import { useGraphStore } from "@/lib/store";
import type { Comparison } from "@/lib/types";
import { PresenterNotes, usePresenterTimer } from "./presenter-notes";

const comparison = (rows: [string, number | null][]) =>
  ({ rows: rows.map(([stage, primary_metric]) => ({ stage, revision_id: "r", primary_metric })) }) as unknown as Comparison;

describe("PresenterNotes", () => {
  it("is collapsed by default and expands with aria wiring", async () => {
    render(<PresenterNotes demoCompleted={[]} comparison={null} />);
    const btn = screen.getByRole("button", { name: "Show notes" });
    expect(btn).toHaveAttribute("aria-expanded", "false");
    expect(btn).toHaveAttribute("aria-controls", "presenter-notes-body");
    expect(screen.getByRole("region", { name: "Presenter notes" })).toHaveTextContent("Space: Next: Baseline");
    await userEvent.click(btn);
    expect(screen.getByRole("button", { name: "Hide notes" })).toHaveAttribute("aria-expanded", "true");
  });

  it("shows the intro before any step", async () => {
    render(<PresenterNotes demoCompleted={[]} comparison={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Show notes" }));
    expect(screen.getByText(PRESENTER_INTRO)).toBeInTheDocument();
    expect(screen.queryByText(PRESENTER_NOTES.baseline, { exact: false })).toBeNull();
  });

  it("shows only the current stage note, no Next paragraph, and the hint names the next stage", async () => {
    render(<PresenterNotes demoCompleted={["baseline", "failure"]} comparison={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Show notes" }));
    expect(screen.getByText(PRESENTER_NOTES.failure)).toBeInTheDocument();
    expect(screen.queryByText(PRESENTER_NOTES.fallback, { exact: false })).toBeNull();
    expect(screen.queryByText(PRESENTER_NOTES.baseline, { exact: false })).toBeNull();
    expect(screen.queryByText(PRESENTER_INTRO)).toBeNull();
    expect(screen.queryByText(/Next,/)).toBeNull();
    expect(screen.getByRole("region")).toHaveTextContent("Space: Next: Fallback");
  });

  it("shows only the current stage score with four decimals", async () => {
    const rows: [string, number | null][] = [["baseline", 0.91234], ["degraded", 0.8], ["transplanted", 0.9]];
    const { rerender } = render(<PresenterNotes demoCompleted={["baseline"]} comparison={comparison(rows)} />);
    await userEvent.click(screen.getByRole("button", { name: "Show notes" }));
    const scores = screen.getByLabelText("Live scores");
    expect(scores).toHaveTextContent("Baseline0.9123");
    expect(scores).not.toHaveTextContent("Degraded");
    rerender(<PresenterNotes demoCompleted={["baseline", "failure"]} comparison={comparison(rows)} />);
    expect(screen.queryByLabelText("Live scores")).toBeNull();
    rerender(<PresenterNotes demoCompleted={["baseline", "failure", "fallback"]} comparison={comparison(rows)} />);
    const degraded = screen.getByLabelText("Live scores");
    expect(degraded).toHaveTextContent("Degraded0.8000");
    expect(degraded).not.toHaveTextContent("Baseline");
  });

  it("has no next stage after the last one", () => {
    render(<PresenterNotes demoCompleted={["baseline", "failure", "fallback", "transplant", "reconstruction"]} comparison={null} />);
    expect(screen.getByRole("region")).toHaveTextContent("Space: Start again");
  });
  it("shows a Start again button only at the end, and it restarts", async () => {
    const onRestart = vi.fn();
    const done = ["baseline", "failure", "fallback", "transplant", "reconstruction"];
    const { rerender } = render(<PresenterNotes demoCompleted={["baseline"]} comparison={null} onRestart={onRestart} />);
    expect(screen.queryByRole("button", { name: "Start again" })).toBeNull();
    rerender(<PresenterNotes demoCompleted={done} comparison={null} onRestart={onRestart} />);
    await userEvent.click(screen.getByRole("button", { name: "Start again" }));
    expect(onRestart).toHaveBeenCalledTimes(1);
    rerender(<PresenterNotes demoCompleted={done} comparison={null} onRestart={onRestart} restartDisabled />);
    expect(screen.getByRole("button", { name: "Start again" })).toBeDisabled();
  });
});

describe("usePresenterTimer", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  const tick = (ms: number) => act(() => void vi.advanceTimersByTime(ms));

  it("starts at the first stage, stops at the last, resets on reset", () => {
    const { result, rerender } = renderHook(({ n }) => usePresenterTimer(n, 5), { initialProps: { n: 0 } });
    tick(5000);
    expect(result.current).toBe(0);
    rerender({ n: 1 });
    tick(3000);
    expect(result.current).toBe(3);
    rerender({ n: 5 });
    tick(10000);
    expect(result.current).toBe(3);
    expect(vi.getTimerCount()).toBe(0);
    rerender({ n: 0 });
    expect(result.current).toBe(0);
  });

  it("clears its interval on unmount", () => {
    const { unmount } = renderHook(() => usePresenterTimer(1, 5));
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe("timer display", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  it("turns to the warning color past 2:00", () => {
    render(<PresenterNotes demoCompleted={["baseline"]} comparison={null} />);
    const timer = screen.getByRole("timer");
    expect(timer).toHaveTextContent("00:00 / 02:00");
    expect(timer).not.toHaveClass("text-state-degraded");
    act(() => void vi.advanceTimersByTime(121_000));
    expect(timer).toHaveTextContent("02:01 / 02:00");
    expect(timer).toHaveClass("text-state-degraded");
  });
});

describe("EditorPresenterNotes", () => {
  it("renders nothing while presenter mode is off, and the strip when on", () => {
    useGraphStore.setState({ presenterMode: false });
    const { rerender } = render(<EditorPresenterNotes />);
    expect(screen.queryByRole("region", { name: "Presenter notes" })).toBeNull();
    act(() => useGraphStore.getState().setPresenterMode(true));
    rerender(<EditorPresenterNotes />);
    expect(screen.getByRole("region", { name: "Presenter notes" })).toBeInTheDocument();
    act(() => useGraphStore.getState().setPresenterMode(false));
  });
});
