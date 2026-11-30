"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ReactFlowProvider } from "@xyflow/react";
import { Canvas } from "@/components/canvas/canvas";
import { AppShell } from "@/components/layout/app-shell";
import { EventPanel } from "@/components/panels/event-panel";
import { Inspector } from "@/components/panels/inspector";
import { OrganLibrary } from "@/components/panels/organ-library";
import { TopBar } from "@/components/panels/top-bar";
import { useEventStream } from "@/hooks/use-event-stream";
import { useGraphActions } from "@/hooks/use-graph-actions";
import { ApiError, getActiveGraph, getComparison, listOrgans } from "@/lib/api";
import { useGraphStore } from "@/lib/store";
import type { OrganMetadata } from "@/lib/types";

// 404 means "nothing yet" (no active revision, no comparison), which is a normal start state.
const unlessMissing = (what: string) => (err: unknown) => {
  if (!(err instanceof ApiError && err.status === 404)) console.warn(`editor: failed to load ${what}`, err);
};

const refreshComparison = () =>
  getComparison()
    .then((c) => useGraphStore.getState().setComparison(c))
    .catch(unlessMissing("comparison"));

function EditorTopBar() {
  const activeRevisionId = useGraphStore((s) => s.activeRevisionId);
  const lastWorkingRevisionId = useGraphStore((s) => s.lastWorkingRevisionId);
  const connection = useGraphStore((s) => s.connection);
  const vitalSigns = useGraphStore((s) => s.vitalSigns);
  const majorityBaseline = useGraphStore((s) => s.comparison?.majority_class_baseline ?? null);
  const { submit, activate, run, validationErrors, requestError, pending } = useGraphActions();

  // Top_Bar has no Activate button and Run needs an Active_Revision, so Submit activates on success.
  const onSubmit = useCallback(async () => {
    const result = await submit();
    if (result?.ok) await activate(result.revision_id);
  }, [submit, activate]);

  const onRun = useCallback(async () => {
    if (await run("test")) await refreshComparison();
  }, [run]);

  return (
    <TopBar
      activeRevisionId={activeRevisionId}
      lastWorkingRevisionId={lastWorkingRevisionId}
      connection={connection}
      vitalSigns={vitalSigns}
      majorityBaseline={majorityBaseline}
      onSubmit={() => void onSubmit()}
      onRun={() => void onRun()}
      pending={pending}
      validationErrors={validationErrors}
      requestError={requestError}
    />
  );
}

function EditorInspector({ organs }: { organs: OrganMetadata[] }) {
  // Select node data, not the node, so dragging (position-only changes) does not re-render this panel.
  const node = useGraphStore((s) => s.nodes.find((n) => n.id === s.selectedNodeId)?.data ?? null);
  const organId = node?.contract.organ_id;
  const organVersion = node?.contract.organ_version;
  const organ = useMemo(
    () => (organId ? organs.find((o) => o.organ_id === organId && o.version === organVersion) : undefined),
    [organs, organId, organVersion],
  );
  return <Inspector node={node} organ={organ} />;
}

function EditorEventPanel() {
  const events = useGraphStore((s) => s.events);
  const comparison = useGraphStore((s) => s.comparison);
  return <EventPanel events={events} comparison={comparison} />;
}

/** The Editor page: all panels bound to the graph store and the Event_Stream (R18.1, R18.2, R16.3). */
export function Editor() {
  const [organs, setOrgans] = useState<OrganMetadata[]>([]);
  useEventStream();

  useEffect(() => {
    let disposed = false;
    listOrgans()
      .then((o) => { if (!disposed) setOrgans(o); })
      .catch(unlessMissing("organs"));
    getActiveGraph()
      .then((rev) => {
        if (disposed) return;
        const { setRevisionIds, loadRevision } = useGraphStore.getState();
        setRevisionIds({ active: rev.revision_id });
        loadRevision(rev);
      })
      .catch(unlessMissing("active revision"));
    void refreshComparison();
    return () => { disposed = true; };
  }, []);

  return (
    <ReactFlowProvider>
      <AppShell
        topBar={<EditorTopBar />}
        organLibrary={<OrganLibrary organs={organs} />}
        canvas={<Canvas />}
        inspector={<EditorInspector organs={organs} />}
        eventPanel={<EditorEventPanel />}
      />
    </ReactFlowProvider>
  );
}
