"use client";

import { useEffect } from "react";
import { ApiError, getActiveGraph, getGraph } from "@/lib/api";
import { API_URL } from "@/lib/config";
import { useGraphStore } from "@/lib/store";
import type { RunEvent } from "@/lib/types";

export const EVENTS_URL = `${API_URL.replace(/^http/, "ws")}/events`;

/** Reconnect delay: 0.5 s doubling per failed attempt, capped at 10 s. */
export const backoffDelay = (attempt: number) => Math.min(500 * 2 ** attempt, 10_000);

// Trust boundary: drop anything that is not a well-formed RunEvent.
function parseRunEvent(raw: unknown): RunEvent | null {
  try {
    const e = JSON.parse(String(raw)) as Partial<RunEvent> | null;
    if (
      e && typeof e.event_type === "string" && typeof e.revision_id === "string" &&
      Array.isArray(e.node_ids) && typeof e.timestamp === "string"
    ) {
      return { run_id: null, payload: {}, ...e } as RunEvent;
    }
  } catch {
    // fall through
  }
  console.warn("event stream: dropped malformed message", raw);
  return null;
}

/** Keeps the canvas in sync with the backend Event_Stream (R16.3 to R16.6). Mount once. */
export function useEventStream(url: string = EVENTS_URL) {
  useEffect(() => {
    const store = useGraphStore.getState;
    let ws: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let attempt = 0;
    let everOpened = false;
    let disposed = false;
    let fetching: string | null = null;

    // R16.4: show the revision the event refers to when the canvas shows another one.
    const showRevision = (id: string) => {
      if (!id || id === store().displayedRevisionId || id === fetching) return; // reset events carry no revision
      fetching = id;
      getGraph(id)
        .then((rev) => { if (!disposed) store().loadRevision(rev); })
        .catch((err) => console.warn("event stream: failed to fetch revision", id, err))
        .finally(() => { if (fetching === id) fetching = null; });
    };

    // R16.5: after a reconnect, re-read the Active_Revision. Node states are kept from the
    // store because the API has no node-state endpoint; the next run_started resets them.
    const resync = () =>
      getActiveGraph()
        .then((rev) => {
          if (disposed) return;
          store().setRevisionIds({ active: rev.revision_id });
          store().loadRevision(rev);
        })
        .catch((err) => {
          if (!(err instanceof ApiError && err.status === 404)) console.warn("event stream: resync failed", err);
        });

    const connect = () => {
      store().setConnection("connecting");
      ws = new WebSocket(url);
      ws.onopen = () => {
        store().setConnection("open");
        attempt = 0;
        if (everOpened) void resync();
        everOpened = true;
      };
      ws.onmessage = (msg) => {
        const event = parseRunEvent(msg.data);
        if (!event) return;
        store().applyRunEvent(event);
        showRevision(event.revision_id);
      };
      ws.onclose = () => {
        if (disposed) return;
        store().setConnection("closed");
        timer = setTimeout(connect, backoffDelay(attempt++));
      };
    };

    connect();
    return () => {
      disposed = true;
      clearTimeout(timer);
      if (ws) {
        ws.onclose = null;
        ws.close();
      }
    };
  }, [url]);
}
