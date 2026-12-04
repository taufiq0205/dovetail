import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CommandPalette, type PaletteAction } from "./command-palette";
import { TopBar, type TopBarProps } from "./top-bar";

const topBarProps = (over: Partial<TopBarProps> = {}): TopBarProps => ({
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
  ...over,
});

const palette = () => screen.queryByRole("dialog", { name: "Actions" });
const options = () => screen.getAllByRole("option").map((o) => o.textContent);

describe("CommandPalette via TopBar", () => {
  it("opens from the Actions button with the input focused (R3.1)", async () => {
    render(<TopBar {...topBarProps()} />);
    expect(palette()).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    expect(palette()).toBeInTheDocument();
    expect(screen.getByRole("combobox")).toHaveFocus();
  });

  it("toggles with Cmd+K and Ctrl+K (R3.2)", async () => {
    render(<TopBar {...topBarProps()} />);
    for (const mod of ["Meta", "Control"]) {
      await userEvent.keyboard(`{${mod}>}k{/${mod}}`);
      expect(palette()).toBeInTheDocument();
      await userEvent.keyboard(`{${mod}>}k{/${mod}}`);
      expect(palette()).toBeNull();
    }
  });

  it("closes on Escape and on backdrop click (R3.3)", async () => {
    render(<TopBar {...topBarProps()} />);
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.keyboard("{Escape}");
    expect(palette()).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.click(palette()!.parentElement!);
    expect(palette()).toBeNull();
  });

  it("lists the six actions and four Add entries (R3.4)", async () => {
    render(<TopBar {...topBarProps()} />);
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    expect(options()).toEqual([
      "Submit graph",
      "Run test split",
      "Roll back",
      "Run demo",
      "Reset demo",
      "Use different dataset",
      "Show guide",
      "Presenter mode",
      "Add Data source",
      "Add Preprocessor",
      "Add Combiner",
      "Add Output",
    ]);
  });

  it("Run demo and Reset demo call their handlers and close (R3.6, R9.3)", async () => {
    const onRunDemo = vi.fn();
    const onResetDemo = vi.fn();
    render(<TopBar {...topBarProps({ onRunDemo, onResetDemo })} />);
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.click(screen.getByRole("option", { name: "Run demo" }));
    expect(onRunDemo).toHaveBeenCalledTimes(1);
    expect(palette()).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.click(screen.getByRole("option", { name: "Reset demo" }));
    expect(onResetDemo).toHaveBeenCalledTimes(1);
    expect(palette()).toBeNull();
  });

  it("Add Combiner calls onAddNode('Combiner') (R3.4)", async () => {
    const onAddNode = vi.fn();
    render(<TopBar {...topBarProps({ onAddNode })} />);
    await userEvent.click(screen.getByRole("button", { name: /Actions/ }));
    await userEvent.click(screen.getByRole("option", { name: "Add Combiner" }));
    expect(onAddNode).toHaveBeenCalledWith("Combiner");
  });
});

describe("CommandPalette", () => {
  const make = () => {
    const fns = [vi.fn(), vi.fn(), vi.fn()];
    const actions: PaletteAction[] = [
      { label: "Alpha", onSelect: fns[0] },
      { label: "Beta", onSelect: fns[1] },
      { label: "Gamma", onSelect: fns[2] },
    ];
    const onClose = vi.fn();
    render(<CommandPalette open onClose={onClose} actions={actions} />);
    return { fns, onClose };
  };

  it("typing filters the list (R3.5)", async () => {
    make();
    await userEvent.type(screen.getByRole("combobox"), "gam");
    expect(options()).toEqual(["Gamma"]);
    await userEvent.type(screen.getByRole("combobox"), "zzz");
    expect(screen.getByText("No matching actions")).toBeInTheDocument();
  });

  it("ArrowDown then Enter invokes the second action and closes (R3.8)", async () => {
    const { fns, onClose } = make();
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(fns[1]).toHaveBeenCalledTimes(1);
    expect(fns[0]).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });
});
