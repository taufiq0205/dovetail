"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ReactFlowProvider, useReactFlow } from "@xyflow/react";
import { X } from "lucide-react";
import { Canvas, buildNode } from "@/components/canvas/canvas";
import { AppShell } from "@/components/layout/app-shell";
import { EventLog } from "@/components/panels/event-panel";
import { RecoveryCard } from "@/components/panels/recovery-card";
import { FailureControls } from "@/components/panels/failure-controls";
import { Button } from "@/components/ui/button";
import { Inspector } from "@/components/panels/inspector";
import { ReconstructControls } from "@/components/panels/reconstruct-controls";
import { TransplantControls } from "@/components/panels/transplant-controls";
import { OrganLibrary } from "@/components/panels/organ-library";
import { DatasetPanel } from "@/components/panels/dataset-panel";
import { FirstRunCard } from "@/components/panels/first-run-card";
import { PresenterBadge } from "@/components/panels/presenter-badge";
import { PresenterNotes } from "@/components/panels/presenter-notes";
import { TopBar } from "@/components/panels/top-bar";
import { useEventStream } from "@/hooks/use-event-stream";
import { useGraphActions } from "@/hooks/use-graph-actions";
import { ApiError, getActiveGraph, getComparison, getExamples, getGraph, listOrgans } from "@/lib/api";
import { useGraphStore } from "@/lib/store";
import type { NodeKind, OrganMetadata } from "@/lib/types";

// 404 or 409 (no scenario loaded yet) means "nothing yet", which is a normal start state.
const unlessMissing = (what: string) => (err: unknown) => {
  if (!(err instanceof ApiError && (err.status === 404 || err.status === 409))) console.warn(`editor: failed to load ${what}`, err);
};

const refreshComparison = () =>
  getComparison()
    .then((c) => useGraphStore.getState().setComparison(c))
    .catch(unlessMissing("comparison"));

const refreshExamples = () =>
  getExamples()
    .then((e) => useGraphStore.getState().setExamples(e))
    .catch(unlessMissing("examples"));

const refreshActiveGraph = () =>
  getActiveGraph()
    .then((rev) => {
      const { setRevisionIds, loadRevision } = useGraphStore.getState();
      setRevisionIds({ active: rev.revision_id });
      loadRevision(rev);
    })
    .catch(unlessMissing("active revision"));
const showActive = async (id: string | null | undefined) => {
  if (!id) return;
  await getGraph(id).then((r) => useGraphStore.getState().loadRevision(r)).catch(unlessMissing("revision"));
  await refreshComparison();
};
function EditorTopBar({ onOpenDatasets }: { onOpenDatasets: () => void }) {
  const demoCompleted = useGraphStore((s) => s.demoCompleted);
  const activeRevisionId = useGraphStore((s) => s.activeRevisionId);
  const lastWorkingRevisionId = useGraphStore((s) => s.lastWorkingRevisionId);
  const connection = useGraphStore((s) => s.connection);
  const hasGraph = useGraphStore((s) => s.nodes.length > 0);
  const guideDismissed = useGraphStore((s) => s.guideDismissed);
  const setGuideDismissed = useGraphStore((s) => s.setGuideDismissed);
  const presenterMode = useGraphStore((s) => s.presenterMode);
  const setPresenterMode = useGraphStore((s) => s.setPresenterMode);
  const { submit, activate, run, rollback, demoRun, demoReset, demoStep, demoRunning, validationErrors, requestError, pending } = useGraphActions();

  // Top_Bar has no Activate button and Run needs an Active_Revision, so Submit activates on success.
  const onSubmit = useCallback(async () => {
    const result = await submit();
    if (result?.ok) await activate(result.revision_id);
  }, [submit, activate]);

  const onRun = useCallback(async () => {
    if (await run("test")) await refreshComparison();
  }, [run]);

  const onRollback = useCallback(async () => {
    const id = await rollback();
    if (!id) return;
    // The event stream also swaps the canvas; fetch here so it works when the stream is down.
    await getGraph(id).then((r) => useGraphStore.getState().loadRevision(r)).catch(unlessMissing("revision"));
  }, [rollback]);

  const onRunDemo = useCallback(async () => {
    if (!(await demoRun())) return;
    await showActive(useGraphStore.getState().activeRevisionId);
    await refreshExamples();
  }, [demoRun]);
  const onStepDemo = useCallback(async () => {
    const result = await demoStep();
    if (!result) return;
    await showActive(useGraphStore.getState().activeRevisionId);
    if (result.step === "reconstruction") await refreshExamples();
  }, [demoStep]);
  const { screenToFlowPosition } = useReactFlow();
  const onAddNode = useCallback((kind: NodeKind) => {
    const { nodes, addNode } = useGraphStore.getState();
    addNode(buildNode({ kind }, screenToFlowPosition({ x: window.innerWidth / 2, y: window.innerHeight / 2 }), nodes));
  }, [screenToFlowPosition]);
  const onResetDemo = useCallback(async () => showActive(await demoReset()), [demoReset]);
  return (
    <>
    <FirstRunCard
      hasGraph={hasGraph}
      dismissed={guideDismissed}
      pending={pending || demoRunning}
      onStepDemo={() => void onStepDemo()}
      onRunDemo={() => void onRunDemo()}
      onDismiss={() => setGuideDismissed(true)}
    />
    <TopBar
      activeRevisionId={activeRevisionId}
      lastWorkingRevisionId={lastWorkingRevisionId}
      connection={connection}
      onSubmit={() => void onSubmit()}
      onRun={() => void onRun()}
      onRollback={() => void onRollback()}
      onRunDemo={() => void onRunDemo()}
      onResetDemo={() => void onResetDemo()}
      onOpenDatasets={onOpenDatasets}
      onAddNode={onAddNode}
      demoRunning={demoRunning}
      demoCompleted={demoCompleted}
      onStepDemo={() => void onStepDemo()}
      onHideGuide={() => setGuideDismissed(true)}
      onShowGuide={() => setGuideDismissed(false)}
      guideDismissed={guideDismissed}
      presenterMode={presenterMode}
      onTogglePresenter={() => setPresenterMode(!presenterMode)}
      pending={pending}
      validationErrors={validationErrors}
      requestError={requestError}
    />
    </>
  );
}

interface CandidateProps {
  candidate?: OrganMetadata;
  onTrained: (c: OrganMetadata) => void;
}
export function EditorInspector({ organs, candidate, onTrained }: { organs: OrganMetadata[] } & CandidateProps) {
  // Select node data, not the node, so dragging (position-only changes) does not re-render this panel.
  const node = useGraphStore((s) => s.nodes.find((n) => n.id === s.selectedNodeId)?.data ?? null);
  const organId = node?.contract.organ_id;
  const organVersion = node?.contract.organ_version;
  const organ = useMemo(
    () => (organId ? organs.find((o) => o.organ_id === organId && o.version === organVersion) : undefined),
    [organs, organId, organVersion],
  );
  const selectNode = useGraphStore((s) => s.selectNode);
  const actions =
    node?.contract.kind === "Organ_Node" ? (
      <>
        <FailureControls contract={node.contract} />
        <TransplantControls contract={node.contract} target={organ} candidate={candidate} onTrained={onTrained} />
        <ReconstructControls contract={node.contract} organ={organ} onChanged={() => void refreshComparison()} />
      </>
    ) : undefined;
  if (!node) return null;
  return (
    <aside
      data-region="inspector"
      aria-label="Inspector"
      className="surface-float relative min-h-0 w-80 overflow-y-auto animate-in fade-in slide-in-from-right-2 duration-200"
    >
      <Button variant="ghost" size="icon-sm" aria-label="Close inspector" className="absolute right-2 top-2" onClick={() => selectNode(null)}>
        <X aria-hidden />
      </Button>
      <Inspector node={node} organ={organ} actions={actions} />
    </aside>
  );
}

function EditorEventLog() {
  return <EventLog events={useGraphStore((s) => s.events)} />;
}

function EditorRecovery() {
  const comparison = useGraphStore((s) => s.comparison);
  const vitalSigns = useGraphStore((s) => s.vitalSigns);
  return <RecoveryCard comparison={comparison} vitalSigns={vitalSigns} />;
}

export function EditorPresenterBadge() {
  const presenterMode = useGraphStore((s) => s.presenterMode);
  const setPresenterMode = useGraphStore((s) => s.setPresenterMode);
  return presenterMode ? <PresenterBadge onExit={() => setPresenterMode(false)} /> : null;
}

export function EditorPresenterNotes() {
  const presenterMode = useGraphStore((s) => s.presenterMode);
  const demoCompleted = useGraphStore((s) => s.demoCompleted);
  const comparison = useGraphStore((s) => s.comparison);
  const { demoReset, pending, demoRunning } = useGraphActions();
  if (!presenterMode) return null;
  return (
    <PresenterNotes
      demoCompleted={demoCompleted}
      comparison={comparison}
      onRestart={() => void demoReset().then(showActive)}
      restartDisabled={pending || demoRunning}
    />
  );
}

/** The Editor page: all panels bound to the graph store and the Event_Stream (R18.1, R18.2, R16.3). */
export function Editor() {
  const [organs, setOrgans] = useState<OrganMetadata[]>([]);
  const [candidates, setCandidates] = useState<OrganMetadata[]>([]);
  const [candidate, setCandidate] = useState<OrganMetadata>();
  const onTrained = useCallback((c: OrganMetadata) => {
    setCandidates((prev) => [...prev, c]);
    setCandidate(c);
  }, []);
  const [datasetOpen, setDatasetOpen] = useState(false);
  // The backend wiped everything on a dataset swap: drop client state, then refetch what exists.
  const onDatasetChanged = useCallback(() => {
    useGraphStore.getState().resetSession();
    setCandidates([]);
    setCandidate(undefined);
    listOrgans().then(setOrgans).catch(unlessMissing("organs"));
    void refreshActiveGraph();
    void refreshComparison();
  }, []);
  useEventStream();
  // Failure injection flips an organ's availability; refetch so the Inspector enables Reconstruct.
  const injections = useGraphStore((s) => s.events.filter((e) => e.event_type === "injection").length);
  useEffect(() => {
    if (injections > 0) listOrgans().then(setOrgans).catch(unlessMissing("organs"));
  }, [injections]);

  useEffect(() => {
    let disposed = false;
    listOrgans()
      .then((o) => { if (!disposed) setOrgans(o); })
      .catch(unlessMissing("organs"));
    void refreshActiveGraph();
    void refreshComparison();
    return () => { disposed = true; };
  }, []);

  return (
    <ReactFlowProvider>
      <AppShell
        topBar={<EditorTopBar onOpenDatasets={() => setDatasetOpen(true)} />}
        organLibrary={<OrganLibrary organs={organs} candidates={candidates} selectedCandidate={candidate} onSelectCandidate={setCandidate} />}
        canvas={<Canvas />}
        inspector={<EditorInspector organs={organs} candidate={candidate} onTrained={onTrained} />}
        eventLog={<EditorEventLog />}
        recovery={<EditorRecovery />}
        presenterNotes={<EditorPresenterNotes />}
        presenterBadge={<EditorPresenterBadge />}
        datasetPanel={datasetOpen ? <DatasetPanel onClose={() => setDatasetOpen(false)} onChanged={onDatasetChanged} /> : null}
      />
    </ReactFlowProvider>
  );
}
