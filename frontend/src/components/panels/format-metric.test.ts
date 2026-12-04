import { describe, expect, it } from "vitest";
import { formatMetric } from "./event-panel";

// Property 3: for finite v, formatMetric(v) has exactly four decimals and parses within 0.00005 of v.
// Validates: Requirements 3.1, 7.12
const CASES = [0, -0, 1, -1, 0.5, 0.12345, 0.99995, 0.00004, -0.00004, 1 / 3, 2 / 3, 0.1 + 0.2, 123.456789, -42.00005, 1e-9, 1e6, Number.MIN_VALUE, Number.EPSILON];

describe("formatMetric", () => {
  it.each(CASES)("formats %s with exactly four decimals within 0.00005", (v) => {
    const s = formatMetric(v);
    expect(s).toMatch(/^-?\d+\.\d{4}$/);
    expect(Math.abs(parseFloat(s) - v)).toBeLessThanOrEqual(0.00005 + 1e-12);
  });
});
