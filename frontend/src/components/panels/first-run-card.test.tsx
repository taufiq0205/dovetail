import userEvent from "@testing-library/user-event";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DEMO_STAGES, stageCaption } from "@/lib/guide";
import { FirstRunCard, type FirstRunCardProps } from "./first-run-card";

const props: FirstRunCardProps = {
  started: false,
  dismissed: false,
  pending: false,
  onStepDemo: () => {},
  onRunDemo: () => {},
  onDismiss: () => {},
};

describe("FirstRunCard", () => {
  it("is hidden once the demo has started", () => {
    const { rerender } = render(<FirstRunCard {...props} />);
    expect(screen.getByRole("heading", { name: "Break a model. Watch the system recover." })).toBeInTheDocument();
    rerender(<FirstRunCard {...props} started />);
    expect(screen.queryByRole("heading")).toBeNull();
    rerender(<FirstRunCard {...props} dismissed />);
    expect(screen.queryByRole("heading")).toBeNull();
    rerender(<FirstRunCard {...props} presenterMode />);
    expect(screen.queryByRole("heading")).toBeNull();
  });

  it("buttons call the step and run actions", async () => {
    const onStepDemo = vi.fn();
    const onRunDemo = vi.fn();
    render(<FirstRunCard {...props} onStepDemo={onStepDemo} onRunDemo={onRunDemo} />);
    await userEvent.click(screen.getByRole("button", { name: "Step demo" }));
    await userEvent.click(screen.getByRole("button", { name: "Run all" }));
    expect(onStepDemo).toHaveBeenCalledOnce();
    expect(onRunDemo).toHaveBeenCalledOnce();
  });
});

describe("stageCaption", () => {
  it("is null before any step", () => expect(stageCaption([])).toBeNull());

  it.each(DEMO_STAGES.map((s, i) => [s, DEMO_STAGES.slice(0, i + 1)] as const))("describes %s", (stage, done) => {
    const text = stageCaption(done);
    expect(text?.toLowerCase().startsWith(stage)).toBe(true);
    expect(text).not.toMatch(/[0-9]\.[0-9]|%/);
  });
});
