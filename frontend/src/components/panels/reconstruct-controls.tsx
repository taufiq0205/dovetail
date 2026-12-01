"use client";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { activateReconstruction, reconstruct } from "@/lib/api";
import type { HistoryShortfall, NodeContract, OrganMetadata, ReconstructionOutcome } from "@/lib/types";
const fmt = (v: number) => v.toFixed(3);
/** Reconstruct a student from history, show eligibility, then activate it (R14.2-14.4). */
export function ReconstructControls({
  contract,
  organ,
  onChanged,
}: {
  contract: NodeContract;
  /** Metadata of the organ on the node; Reconstruct needs its artifact unavailable. */
  organ?: OrganMetadata;
  /** Called after reconstruct or activate so the comparison can refresh. */
  onChanged?: () => void;
}) {
  const [outcome, setOutcome] = useState<ReconstructionOutcome | null>(null);
  const [shortfall, setShortfall] = useState<HistoryShortfall | null>(null);
  const [activated, setActivated] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const { organ_id, organ_version } = contract;
  const unavailable = organ?.availability === "unavailable" && organ_id != null && organ_version != null;
  const act = async (fn: () => Promise<void>) => {
    setPending(true);
    setError(null);
    try {
      await fn();
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPending(false);
    }
  };
  const start = () =>
    act(async () => {
      setActivated(false);
      const r = await reconstruct(organ_id!, organ_version!);
      setOutcome(r.ok ? r.outcome : null);
      setShortfall(r.ok ? null : r.shortfall);
    });
  const records = outcome ? outcome.train_records + outcome.holdout_records : shortfall?.available;
  return (
    <section aria-label="Reconstruction" className="flex flex-col gap-2">
      <Button variant="outline" disabled={pending || !unavailable} onClick={() => void start()}>
        Reconstruct
      </Button>
      {!unavailable ? (
        <p className="text-xs text-muted-foreground">Available when the organ artifact is unavailable.</p>
      ) : null}
      {records != null ? (
        <p className="text-xs" aria-label="History records">
          History records: {records}
          {shortfall ? ` of ${shortfall.required} required` : ""}
        </p>
      ) : null}
      {shortfall ? (
        <p role="alert" className="text-xs text-destructive">
          {shortfall.detail}
        </p>
      ) : null}
      {outcome ? (
        <div className="flex flex-col gap-1 text-xs" aria-label="Student result">
          <p className="font-port">
            Student {outcome.organ_id} v{outcome.organ_version} ({outcome.distillation})
          </p>
          <p>
            Agreement {fmt(outcome.agreement)} vs Majority_Prediction_Agreement {fmt(outcome.majority_agreement)}
          </p>
          <Badge variant={outcome.eligible ? "secondary" : "destructive"} className="w-fit">
            {outcome.eligible ? "Eligible" : "Rejected"}
          </Badge>
          {activated ? <p role="status">Student activated</p> : null}
          <Button
            disabled={pending || !outcome.eligible || activated}
            onClick={() =>
              void act(async () => {
                await activateReconstruction(outcome.reconstruction_id);
                setActivated(true);
              })
            }
          >
            Activate student
          </Button>
        </div>
      ) : null}
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </section>
  );
}
