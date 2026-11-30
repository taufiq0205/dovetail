"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { disableNode, makeArtifactUnavailable, restoreFailure } from "@/lib/api";
import type { NodeContract } from "@/lib/types";
/** Disable / Make unavailable / Restore for the selected Organ_Node (R8.5). */
export function FailureControls({ contract }: { contract: NodeContract }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const { node_id, organ_id, organ_version } = contract;
  const hasArtifact = organ_id != null && organ_version != null;
  const act = async (fn: () => Promise<unknown>) => {
    setPending(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPending(false);
    }
  };
  return (
    <>
      <Button variant="outline" disabled={pending} onClick={() => void act(() => disableNode(node_id))}>
        Disable node
      </Button>
      <Button
        variant="outline"
        disabled={pending || !hasArtifact}
        onClick={() => void act(() => makeArtifactUnavailable(organ_id!, organ_version!, node_id))}
      >
        Make artifact unavailable
      </Button>
      <Button
        variant="outline"
        disabled={pending}
        onClick={() =>
          void act(() => restoreFailure({ node_id, ...(hasArtifact && { organ_id: organ_id!, version: organ_version! }) }))
        }
      >
        Restore
      </Button>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </>
  );
}
