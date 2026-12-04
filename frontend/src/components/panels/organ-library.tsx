"use client";

import type { DragEvent, ReactNode } from "react";
import {
  DND_MIME,
  contractFor,
  encodeDragPayload,
  type DragPayload,
} from "@/components/canvas/dnd";
import { StatusBadge } from "@/components/canvas/status-badge";
import { Separator } from "@/components/ui/separator";
import { ORGAN_LIBRARY_GUIDE } from "@/lib/guide";
import type { NodeKind, OrganMetadata, PortType } from "@/lib/types";

export const NODE_TYPES: { kind: NodeKind; label: string }[] = [
  { kind: "Data_Source", label: "Data source" },
  { kind: "Preprocessor", label: "Preprocessor" },
  { kind: "Combiner", label: "Combiner" },
  { kind: "Output", label: "Output" },
];

const PORT_LEGEND: { type: PortType; meaning: string }[] = [
  { type: "TabularFrame", meaning: "Raw rows from the dataset" },
  { type: "FeatureMatrix", meaning: "Rows ordered by the feature schema" },
  { type: "ClassProbabilities", meaning: "One probability per class" },
  { type: "ClassPredictions", meaning: "One predicted class per row" },
];

function startDrag(e: DragEvent, payload: DragPayload) {
  e.dataTransfer.setData(DND_MIME, encodeDragPayload(payload));
  e.dataTransfer.effectAllowed = "move";
}

/** Port types the dropped node will get, read from the same contract the Canvas builds. */
function Ports({ payload }: { payload: DragPayload }) {
  const { inputs, outputs } = contractFor("preview", payload);
  const types = (ports: { port_type: PortType }[]) =>
    [...new Set(ports.map((p) => p.port_type))].join(", ");
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-2 font-port text-[11px] text-muted-foreground">
      <dt>in</dt>
      <dd>{types(inputs) || "none"}</dd>
      <dt>out</dt>
      <dd>{types(outputs) || "none"}</dd>
    </dl>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-2">
      <h3 className="text-xs font-medium text-muted-foreground">{title}</h3>
      {children}
    </section>
  );
}

const itemClass =
  "flex cursor-grab flex-col gap-1 rounded-md border border-border bg-panel-raised px-2.5 py-2 text-sm active:cursor-grabbing focus-visible:outline-2 focus-visible:outline-ring";

/** Drag sources for node types and registered organs, plus a port-type legend (R2.7, R17.1). */
export function OrganLibrary({
  organs,
  candidates = [],
  onSelectCandidate,
  selectedCandidate,
}: {
  organs: OrganMetadata[];
  /** Transplant candidates for the failed organ (filled in by task 13). */
  candidates?: OrganMetadata[];
  onSelectCandidate?: (organ: OrganMetadata) => void;
  selectedCandidate?: OrganMetadata;
}) {
  const organItem = (organ: OrganMetadata, candidate = false) => (
    <li
      key={`${organ.organ_id}@${organ.version}`}
      draggable
      tabIndex={0}
      aria-label={`${candidate ? "Candidate" : "Organ"} ${organ.organ_id} version ${organ.version}`}
      role={candidate ? "option" : undefined}
      aria-selected={candidate ? organ === selectedCandidate : undefined}
      onClick={candidate ? () => onSelectCandidate?.(organ) : undefined}
      onKeyDown={
        candidate
          ? (e) => e.key === "Enter" && onSelectCandidate?.(organ)
          : undefined
      }
      onDragStart={(e) => startDrag(e, { kind: "Organ_Node", organ })}
      className={`${itemClass} ${candidate && organ === selectedCandidate ? "border-ring" : ""}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="truncate font-port text-foreground">
          {organ.organ_id}{" "}
          <span className="text-muted-foreground">v{organ.version}</span>
        </span>
        <StatusBadge
          state={organ.availability === "available" ? "Healthy" : "Failed"}
        />
      </div>
      <span className="text-xs text-muted-foreground">
        {organ.model_family}
      </span>
      <Ports payload={{ kind: "Organ_Node", organ }} />
    </li>
  );

  return (
    <div className="flex flex-col gap-4 p-3">
      <div className="flex flex-col gap-1">
        <h2 className="text-sm font-medium">Organ library</h2>
        <p className="text-xs text-muted-foreground">{ORGAN_LIBRARY_GUIDE}</p>
      </div>

      <Section title="Node types">
        <ul className="flex flex-col gap-1.5">
          {NODE_TYPES.map((t) => (
            <li
              key={t.kind}
              draggable
              tabIndex={0}
              aria-label={`Node type ${t.label}`}
              onDragStart={(e) => startDrag(e, { kind: t.kind })}
              className={itemClass}
            >
              <span>{t.label}</span>
              <Ports payload={{ kind: t.kind }} />
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Registered organs">
        {organs.length ? (
          <ul className="flex flex-col gap-1.5">
            {organs.map((o) => organItem(o))}
          </ul>
        ) : (
          <p className="text-xs text-muted-foreground">
            No organs yet. Train the base organs to fill this list.
          </p>
        )}
      </Section>

      <Section title="Transplant candidates">
        {candidates.length ? (
          <ul
            role="listbox"
            aria-label="Transplant candidates"
            className="flex flex-col gap-1.5"
          >
            {candidates.map((c) => organItem(c, true))}
          </ul>
        ) : (
          <p className="text-xs text-muted-foreground">
            Candidates appear here after an organ fails.
          </p>
        )}
      </Section>

      <Separator />

      <Section title="Port types">
        <dl className="flex flex-col gap-1.5 text-xs">
          {PORT_LEGEND.map((p) => (
            <div key={p.type}>
              <dt className="font-port text-foreground">{p.type}</dt>
              <dd className="text-muted-foreground">{p.meaning}</dd>
            </div>
          ))}
        </dl>
      </Section>
    </div>
  );
}
