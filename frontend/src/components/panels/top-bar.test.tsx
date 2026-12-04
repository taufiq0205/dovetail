import userEvent from "@testing-library/user-event";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ConnectionStatus } from "@/lib/store";
import type { SchemaViolation, ValidationError } from "@/lib/types";
import { TopBar, type TopBarProps } from "./top-bar";

const props: TopBarProps = {
  activeRevisionId: "rev-2",
  lastWorkingRevisionId: "rev-1",
  connection: "open",
  onSubmit: () => {},
  onRun: () => {},
  onRollback: () => {},
  onRunDemo: () => {},
  onResetDemo: () => {},
  onAddNode: () => {},
  pending: false,
};

describe("TopBar", () => {
  it("shows the Dovetail pill with the revision in mono (R2.1, R2.2)", () => {
    render(<TopBar {...props} />);
    expect(screen.getByText("Dovetail")).toBeInTheDocument();
    const rev = screen.getByText("rev-2");
    expect(rev).toHaveClass("font-mono");
  });

  it("shows the — placeholder without a revision (R2.2)", () => {
    render(<TopBar {...props} activeRevisionId={null} />);
    expect(screen.getByText("—")).toHaveClass("font-mono");
  });

  it.each([
    ["open", "Event stream: Live", "bg-state-healthy", true],
    ["connecting", "Event stream: Connecting", "bg-state-recovering", false],
    ["closed", "Event stream: Disconnected, reconnecting", "bg-state-failed", false],
  ] as [ConnectionStatus, string, string, boolean][])(
    "Live_Dot for %s: label, dot class, data-connection, ping (R2.3, R2.4, R2.5)",
    (connection, label, dotClass, ping) => {
      const { container } = render(<TopBar {...props} connection={connection} />);
      const dot = screen.getByRole("status", { name: label });
      expect(dot).toHaveAttribute("data-connection", connection);
      expect(dot.querySelector(`.${dotClass}`)).not.toBeNull();
      expect(container.querySelector(".animate-ping") !== null).toBe(ping);
    },
  );

  it("renders exactly one Run button that calls onRun (R4.1, R4.2)", async () => {
    const onRun = vi.fn();
    render(<TopBar {...props} onRun={onRun} />);
    const runs = screen.getAllByRole("button", { name: "Run" });
    expect(runs).toHaveLength(1);
    await userEvent.click(runs[0]);
    expect(onRun).toHaveBeenCalledOnce();
  });

  it("shows the request error and every validation item (R8.1, R8.2, R8.4)", () => {
    const errors = [
      { detail: "cycle in graph" } as unknown as ValidationError,
      { path: "nodes.0", message: "bad kind" } as unknown as SchemaViolation,
    ];
    render(<TopBar {...props} requestError="request failed" validationErrors={errors} />);
    const alert = within(screen.getByRole("alert"));
    expect(alert.getByText("request failed")).toBeInTheDocument();
    expect(alert.getByText("cycle in graph")).toBeInTheDocument();
    expect(alert.getByText("nodes.0: bad kind")).toBeInTheDocument();
  });

  it("renders no message area without errors", () => {
    render(<TopBar {...props} />);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
describe("TopBar step demo button", () => {
  it("names the next stage and pulses only when a step is available and idle", () => {
    const { rerender } = render(<TopBar {...props} onStepDemo={() => {}} />);
    expect(screen.getByRole("button", { name: "Start: Baseline" })).toHaveClass("animate-cue-ring", "motion-reduce:animate-none");
    rerender(<TopBar {...props} onStepDemo={() => {}} demoCompleted={["baseline"]} />);
    expect(screen.getByRole("button", { name: "Next: Failure" })).toHaveClass("animate-cue-ring");
    rerender(<TopBar {...props} onStepDemo={() => {}} demoCompleted={["baseline"]} pending />);
    expect(screen.getByRole("button", { name: "Next: Failure" })).not.toHaveClass("animate-cue-ring");
    rerender(<TopBar {...props} onStepDemo={() => {}} demoCompleted={["baseline"]} demoRunning />);
    expect(screen.getByRole("button", { name: "Next: Failure" })).not.toHaveClass("animate-cue-ring");
    rerender(<TopBar {...props} onStepDemo={() => {}} demoCompleted={["baseline", "failure", "fallback", "transplant", "reconstruction"]} />);
    expect(screen.getByRole("button", { name: "Done" })).not.toHaveClass("animate-cue-ring");
  });
});
