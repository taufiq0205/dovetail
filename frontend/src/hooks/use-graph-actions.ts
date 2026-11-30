import { useCallback, useState } from "react";

import { activateGraph, rollback as rollbackRequest, startRun, submitGraph } from "@/lib/api";
import { highlightsFrom, toGraphSpec } from "@/lib/graph-spec";
import { useGraphStore } from "@/lib/store";
import type { RunResult, SchemaViolation, Split, SubmitGraphResult, ValidationError } from "@/lib/types";

type GraphErrors = (ValidationError | SchemaViolation)[];

/** Submit, activate, and run actions against the API, writing outcomes to the graph store. */
export function useGraphActions() {
  // shortcut: errors live in this hook instance, move them to the store if another component must show them.
  const [validationErrors, setValidationErrors] = useState<GraphErrors>([]);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  // Wraps a request: clears and records transport errors, never throws to the caller.
  const guard = useCallback(async <T,>(fn: () => Promise<T>): Promise<T | null> => {
    setPending(true);
    setRequestError(null);
    try {
      return await fn();
    } catch (e) {
      setRequestError(e instanceof Error ? e.message : String(e));
      return null;
    } finally {
      setPending(false);
    }
  }, []);

  const submit = useCallback(
    () =>
      guard(async (): Promise<SubmitGraphResult> => {
        const { nodes, edges, setHighlights } = useGraphStore.getState();
        const result = await submitGraph(toGraphSpec(nodes, edges));
        if (result.ok) {
          useGraphStore.setState({ displayedRevisionId: result.revision_id });
          setHighlights({ nodeIds: [], edgeIds: [] });
          setValidationErrors([]);
        } else {
          setHighlights(highlightsFrom(result.errors));
          setValidationErrors(result.errors);
        }
        return result;
      }),
    [guard],
  );

  /** Activates the given revision, or the displayed one. */
  const activate = useCallback(
    (revisionId?: string) =>
      guard(async () => {
        const id = revisionId ?? useGraphStore.getState().displayedRevisionId;
        if (!id) throw new Error("No submitted revision to activate");
        const { active_revision_id } = await activateGraph(id);
        useGraphStore.getState().setRevisionIds({ active: active_revision_id });
        return active_revision_id;
      }),
    [guard],
  );

  const run = useCallback(
    (split: Split = "test") =>
      guard(async (): Promise<RunResult> => {
        const result = await startRun(split);
        useGraphStore.getState().setVitalSigns(result.vital_signs);
        return result;
      }),
    [guard],
  );

  /** R10.2: activate the Last_Working_Revision and show it. */
  const rollback = useCallback(
    () =>
      guard(async () => {
        const { active_revision_id } = await rollbackRequest();
        useGraphStore.getState().setRevisionIds({ active: active_revision_id });
        return active_revision_id;
      }),
    [guard],
  );
  return { submit, activate, run, rollback, validationErrors, requestError, pending };
}
