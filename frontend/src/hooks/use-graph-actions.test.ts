import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { useGraphActions } from "./use-graph-actions";
const api = vi.hoisted(() => ({ runDemo: vi.fn(), stepDemo: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
const failure = { detail: "too low", step: "fallback", measured: 0.1, threshold: 0.5, hint: "The demo's own check stopped here; your file is not broken." };
describe("demo failures", () => {
  it("keeps the existing message and appends the hint on /demo/step 409", async () => {
    api.stepDemo.mockResolvedValue({ ok: false, failure });
    const { result } = renderHook(() => useGraphActions());
    await act(() => result.current.demoStep());
    expect(result.current.requestError).toBe(`Demo check failed at fallback: measured 0.1, threshold 0.5. too low ${failure.hint}`);
  });
  it("appends the hint on /demo/run 409", async () => {
    api.runDemo.mockResolvedValue({ ok: false, failure });
    const { result } = renderHook(() => useGraphActions());
    await act(() => result.current.demoRun());
    expect(result.current.requestError).toContain("Demo check failed at fallback");
    expect(result.current.requestError).toContain("your file is not broken");
  });
});
