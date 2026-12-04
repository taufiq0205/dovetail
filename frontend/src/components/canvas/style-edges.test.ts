import { describe, expect, it } from "vitest";

import type { GraphEdge } from "@/lib/store";
import type { NodeState } from "@/lib/types";

import { styleEdges } from "./canvas";

// Property 2 (Validates: Requirements 2.1, 2.2), checked over every source/target state pair.
const STATES: NodeState[] = ["Idle", "Running", "Healthy", "Degraded", "Failed", "Recovering"];
const cases = STATES.flatMap((source) => STATES.map((target) => ({ source, target })));

describe("styleEdges failed routes", () => {
  it.each(cases)("source=$source target=$target", ({ source, target }) => {
    const edge: GraphEdge = { id: "e", source: "s", target: "t" };
    const states: Record<string, NodeState> = { s: source, t: target };
    for (const highlighted of [new Set<string>(), new Set(["e"])]) {
      const [out] = styleEdges([edge], (id) => states[id], highlighted);
      const failed = source === "Failed" || target === "Failed";

      expect(out.label === "✕").toBe(failed);
      expect(Boolean(out.style?.strokeDasharray)).toBe(failed || source === "Degraded");
      if (failed) expect(out.style?.strokeDasharray).toBe("6 4");
      if (source === "Healthy" && !failed) expect(out.style?.strokeDasharray).toBeUndefined();
    }
  });
});
