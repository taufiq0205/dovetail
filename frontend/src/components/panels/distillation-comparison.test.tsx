import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DistillationComparison } from "./event-panel";

describe("DistillationComparison", () => {
  it("shows both students to 4 decimals", () => {
    render(
      <DistillationComparison
        distillation={{ soft: { agreement: 0.9, macro_f1: 0.81234 }, hard: { agreement: 0.75, macro_f1: 0.7 } }}
      />,
    );
    expect(screen.getByText("Agreement 0.9000")).toBeTruthy();
    expect(screen.getByText("Macro-F1 0.8123")).toBeTruthy();
    expect(screen.getByText("Macro-F1 0.7000")).toBeTruthy();
    expect(screen.getByText("hard student")).toBeTruthy();
  });
  it("renders nothing when null", () => {
    const { container } = render(<DistillationComparison distillation={null} />);
    expect(container.firstChild).toBeNull();
  });
});
