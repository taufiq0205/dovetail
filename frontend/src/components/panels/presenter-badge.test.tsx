import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { PresenterBadge } from "@/components/panels/presenter-badge";

describe("PresenterBadge", () => {
  it("announces presenter mode and its keys", () => {
    render(<PresenterBadge onExit={() => {}} />);
    expect(screen.getByRole("status", { name: "Presenter mode is on" })).toHaveTextContent("Presenter mode");
    expect(screen.getByText(/Space next/)).toBeInTheDocument();
  });

  it("exits presenter mode from the Exit button", () => {
    const onExit = vi.fn();
    render(<PresenterBadge onExit={onExit} />);
    fireEvent.click(screen.getByRole("button", { name: "Exit" }));
    expect(onExit).toHaveBeenCalledOnce();
  });
});
