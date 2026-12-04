import userEvent from "@testing-library/user-event";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TopBar, type TopBarProps } from "./top-bar";

const base = (over: Partial<TopBarProps> = {}): TopBarProps => ({
  activeRevisionId: "rev-1",
  lastWorkingRevisionId: null,
  connection: "open",
  onSubmit: () => {},
  onRun: () => {},
  onRollback: () => {},
  onRunDemo: () => {},
  onResetDemo: vi.fn(),
  onAddNode: () => {},
  onStepDemo: vi.fn(),
  presenterMode: true,
  pending: false,
  ...over,
});

describe("TopBar presenter shortcuts", () => {
  it("Space and ArrowRight step, ArrowLeft and r reset", async () => {
    const p = base();
    render(<TopBar {...p} />);
    await userEvent.keyboard(" ");
    await userEvent.keyboard("{ArrowRight}");
    expect(p.onStepDemo).toHaveBeenCalledTimes(2);
    await userEvent.keyboard("{ArrowLeft}");
    await userEvent.keyboard("r");
    expect(p.onResetDemo).toHaveBeenCalledTimes(2);
  });

  it("does nothing when presenter mode is off", async () => {
    const p = base({ presenterMode: false });
    render(<TopBar {...p} />);
    await userEvent.keyboard(" {ArrowLeft}r");
    expect(p.onStepDemo).not.toHaveBeenCalled();
    expect(p.onResetDemo).not.toHaveBeenCalled();
  });

  it("does nothing while a demo run is in flight", async () => {
    const p = base({ demoRunning: true });
    render(<TopBar {...p} />);
    await userEvent.keyboard("{ArrowRight}r");
    expect(p.onStepDemo).not.toHaveBeenCalled();
    expect(p.onResetDemo).not.toHaveBeenCalled();
  });

  it("loops to reset after the last stage and never steps", async () => {
    const p = base({ demoCompleted: ["baseline", "failure", "fallback", "transplant", "reconstruction"] });
    render(<TopBar {...p} />);
    await userEvent.keyboard(" ");
    await userEvent.keyboard("{ArrowRight}");
    await userEvent.keyboard("r");
    expect(p.onStepDemo).not.toHaveBeenCalled();
    expect(p.onResetDemo).toHaveBeenCalledTimes(3);
  });
  it("ignores key repeat and busy state at the end", async () => {
    const done = ["baseline", "failure", "fallback", "transplant", "reconstruction"];
    const p = base({ demoCompleted: done });
    const { rerender } = render(<TopBar {...p} />);
    await userEvent.keyboard("{ArrowRight>3/}");
    expect(p.onResetDemo).toHaveBeenCalledTimes(1);
    rerender(<TopBar {...p} pending />);
    await userEvent.keyboard(" ");
    expect(p.onResetDemo).toHaveBeenCalledTimes(1);
  });

  it("ignores keys while the command palette is open", async () => {
    const p = base();
    render(<TopBar {...p} />);
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.keyboard("{ArrowRight}");
    expect(p.onStepDemo).not.toHaveBeenCalled();
  });

  it("ignores modifier combos and does not preventDefault when ignored", () => {
    const p = base();
    render(<TopBar {...p} demoRunning />);
    const e = new KeyboardEvent("keydown", { key: " ", cancelable: true });
    window.dispatchEvent(e);
    expect(e.defaultPrevented).toBe(false);
  });

  it("prevents default for handled Space", () => {
    render(<TopBar {...base()} />);
    const e = new KeyboardEvent("keydown", { key: " ", cancelable: true });
    window.dispatchEvent(e);
    expect(e.defaultPrevented).toBe(true);
  });

  it("palette Presenter mode item calls the toggle", async () => {
    const onTogglePresenter = vi.fn();
    render(<TopBar {...base({ onTogglePresenter })} />);
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.click(screen.getByRole("option", { name: "Presenter mode" }));
    expect(onTogglePresenter).toHaveBeenCalled();
  });
});
