"use client";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, trainCandidate, transplant } from "@/lib/api";
import type {
  CompatibilityReport,
  IncompatibleDetail,
  NodeContract,
  OrganMetadata,
  TransplantOutcome,
} from "@/lib/types";

/** For each slot in the target order, where the candidate holds that value (-1 when absent). */
export function reorderMapping(target: string[], candidate: string[]) {
  return target.map((name, to) => ({ name, to, from: candidate.indexOf(name) }));
}

function Mapping({ title, target, candidate }: { title: string; target: string[]; candidate: string[] }) {
  const rows = reorderMapping(target, candidate);
  return (
    <div className="flex flex-col gap-1">
      <h4 className="text-xs text-muted-foreground">{title}</h4>
      <ul aria-label={title} className="flex flex-col gap-0.5 font-port text-xs">
        {rows.map((r) => (
          <li key={r.name}>
            {r.name}: {r.from < 0 ? "missing" : `${r.from} → ${r.to}`}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Train a candidate, check it against the failed node, show the adapter mapping, then transplant (R12.4, R12.6). */
export function TransplantControls({
  contract,
  target,
  candidate,
  onTrained,
}: {
  contract: NodeContract;
  /** Metadata of the organ currently on the failed node. */
  target?: OrganMetadata;
  /** Candidate chosen in the Organ_Library. */
  candidate?: OrganMetadata;
  onTrained: (candidate: OrganMetadata) => void;
}) {
  const [report, setReport] = useState<CompatibilityReport | null>(null);
  const [incompatible, setIncompatible] = useState<IncompatibleDetail | null>(null);
  const [outcome, setOutcome] = useState<TransplantOutcome | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const { node_id } = contract;
  const cid = candidate?.organ_id;
  const cver = candidate?.version;

  // Reset results during render when the pick changes (react.dev "adjusting state when a prop changes").
  const pick = `${node_id}:${cid}:${cver}`;
  const [shownPick, setShownPick] = useState(pick);
  if (shownPick !== pick) {
    setShownPick(pick);
    setReport(null);
    setIncompatible(null);
    setOutcome(null);
  }

  // Check compatibility as soon as a candidate is picked.
  useEffect(() => {
    if (cid == null || cver == null) return;
    let stale = false;
    transplant({ organ_id: cid, version: cver, node_id }, "check")
      .then((r) => {
        if (stale) return;
        if (r.ok) setReport(r.result);
        else setIncompatible(r.incompatible);
      })
      .catch((e) => !stale && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      stale = true;
    };
  }, [cid, cver, node_id]);

  const act = async (fn: () => Promise<void>) => {
    setPending(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof ApiError || e instanceof Error ? e.message : String(e));
    } finally {
      setPending(false);
    }
  };

  const start = () =>
    act(async () => {
      if (!candidate) return;
      const r = await transplant({ organ_id: candidate.organ_id, version: candidate.version, node_id }, "activate");
      if (r.ok) setOutcome(r.result);
      else setIncompatible(r.incompatible);
    });

  return (
    <section aria-label="Transplant" className="flex flex-col gap-2">
      <Button
        variant="outline"
        disabled={pending}
        onClick={() => void act(async () => onTrained(await trainCandidate(node_id)))}
      >
        Train candidate
      </Button>
      {!candidate ? (
        <p className="text-xs text-muted-foreground">Pick a transplant candidate in the Organ library.</p>
      ) : (
        <p className="font-port text-xs">
          Candidate {candidate.organ_id} v{candidate.version}
        </p>
      )}
      {incompatible ? (
        <div role="alert" className="flex flex-col gap-1 text-xs text-destructive">
          <p>{incompatible.detail}</p>
          {incompatible.missing_features.length ? (
            <p>Missing features: {incompatible.missing_features.join(", ")}</p>
          ) : null}
          {incompatible.mismatched_classes.length ? (
            <p>Mismatched classes: {incompatible.mismatched_classes.join(", ")}</p>
          ) : null}
        </div>
      ) : null}
      {report ? (
        <div className="flex flex-col gap-2 text-xs" aria-label="Compatibility">
          <p>Compatible: port types match, features and classes present.</p>
          {report.feature_order_differs && target && candidate ? (
            <Mapping title="Feature reordering" target={target.feature_schema} candidate={candidate.feature_schema} />
          ) : (
            <p className="text-muted-foreground">Feature order matches.</p>
          )}
          {report.class_order_differs && target && candidate ? (
            <Mapping title="Class reordering" target={target.class_ordering} candidate={candidate.class_ordering} />
          ) : (
            <p className="text-muted-foreground">Class order matches.</p>
          )}
        </div>
      ) : null}
      {outcome ? (
        <p role="status" className="text-xs" aria-label="Validation result">
          Validation_Split score {outcome.score.toFixed(3)} vs threshold {outcome.threshold.toFixed(3)}:{" "}
          {outcome.activated ? "transplant activated" : "not activated"}
        </p>
      ) : null}
      <Button disabled={pending || !report} onClick={() => void start()}>
        Start transplant
      </Button>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </section>
  );
}
