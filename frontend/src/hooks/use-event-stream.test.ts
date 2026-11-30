import { describe, expect, it } from "vitest";
import { backoffDelay, EVENTS_URL } from "./use-event-stream";

describe("event stream", () => {
  it("doubles the reconnect delay from 0.5 s and caps it at 10 s", () => {
    expect([0, 1, 2, 3, 4, 5, 6, 20].map(backoffDelay)).toEqual([500, 1000, 2000, 4000, 8000, 10_000, 10_000, 10_000]);
  });

  it("derives the WebSocket URL from the API base", () => {
    expect(EVENTS_URL).toMatch(/^wss?:\/\/.+\/events$/);
  });
});
