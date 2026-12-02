import userEvent from "@testing-library/user-event";
import { ReactFlowProvider } from "@xyflow/react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "./app-shell";

const fitView = vi.fn();
vi.mock("@xyflow/react", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@xyflow/react")>()),
  useReactFlow: () => ({ fitView }),
}));

function setup() {
  const { container } = render(
    <ReactFlowProvider>
      <AppShell
        topBar={<div data-testid="top" />}
        organLibrary={<div>library body</div>}
        canvas={<div>canvas body</div>}
        inspector={<div data-testid="inspector" />}
        eventLog={<div>history body</div>}
        recovery={<div>recovery body</div>}
      />
    </ReactFlowProvider>,
  );
  return container;
}

describe("AppShell", () => {
  it("renders the canvas full-bleed with floating regions", () => {
    const c = setup();
    expect(c.querySelector('[data-region="canvas"]')).toHaveClass("absolute", "inset-0");
    expect(screen.getByText("canvas body")).toBeInTheDocument();
    expect(c.querySelector('[data-region="toolbar"]')).toBeInTheDocument();
    expect(c.querySelector('[data-region="recovery"]')).toBeInTheDocument();
    expect(screen.getByTestId("top")).toBeInTheDocument();
    expect(screen.getByTestId("inspector")).toBeInTheDocument();
  });

  it("shows library and history only when toggled, one at a time", async () => {
    const user = userEvent.setup();
    setup();
    expect(screen.queryByText("library body")).toBeNull();
    expect(screen.queryByText("history body")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Add node" }));
    expect(screen.getByText("library body")).toBeInTheDocument();
    expect(screen.queryByText("history body")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Event history" }));
    expect(screen.getByText("history body")).toBeInTheDocument();
    expect(screen.queryByText("library body")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Event history" }));
    expect(screen.queryByText("history body")).toBeNull();
  });

  it("labels every toolbar button and Fit view calls fitView", async () => {
    const user = userEvent.setup();
    const c = setup();
    const buttons = c.querySelectorAll('[data-region="toolbar"] button');
    expect(buttons).toHaveLength(3);
    buttons.forEach((b) => expect(b.getAttribute("aria-label")).toBeTruthy());
    await user.click(screen.getByRole("button", { name: "Fit view" }));
    expect(fitView).toHaveBeenCalledTimes(1);
  });
});
