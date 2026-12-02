import type { ReactNode } from "react";
import { StatusBadge } from "@/components/canvas/status-badge";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import type { NodeContract, NodeState, OrganMetadata, Port } from "@/lib/types";

export interface InspectorNode {
  contract: NodeContract;
  state: NodeState;
  failureReason?: string | null;
}

interface InspectorProps {
  node: InspectorNode | null;
  /** Registry metadata for the selected Organ_Node, when loaded. */
  organ?: OrganMetadata;
  /** Slot for Restore / Transplant / Reconstruct controls (later tasks). */
  actions?: ReactNode;
}

/** Selected node's state, contract ports and organ metadata (R17.6). */
export function Inspector({ node, organ, actions }: InspectorProps) {
  if (!node) {
    return (
      <div className="p-4">
        <h2 className="text-sm font-medium">Inspector</h2>
        <p className="mt-2 text-sm text-muted-foreground">Select a node to inspect it.</p>
      </div>
    );
  }
  const { contract, state, failureReason } = node;
  const isOrgan = contract.kind === "Organ_Node";

  return (
    <div className="flex flex-col gap-4 p-4" data-node-id={contract.node_id}>
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between gap-2 pr-8">
          <h2 className="truncate text-sm font-medium" title={contract.node_id}>
            {contract.node_id}
          </h2>
          <StatusBadge state={state} />
        </div>
        <p className="text-xs text-muted-foreground">{contract.kind.replace("_", " ")}</p>
        {failureReason ? (
          <p role="alert" className="text-xs text-state-failed">
            {failureReason}
          </p>
        ) : null}
      </div>

      <Separator />
      <PortList title="Inputs" ports={contract.inputs} />
      <PortList title="Outputs" ports={contract.outputs} />

      {isOrgan ? (
        <>
          <Separator />
          <OrganDetails contract={contract} organ={organ} />
        </>
      ) : null}

      {actions ? (
        <>
          <Separator />
          <div data-slot="inspector-actions" className="flex flex-col gap-2">
            {actions}
          </div>
        </>
      ) : null}
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-xs font-medium text-muted-foreground uppercase">{title}</h3>
      {children}
    </section>
  );
}

function PortList({ title, ports }: { title: string; ports: Port[] }) {
  return (
    <Section title={title}>
      {ports.length === 0 ? (
        <p className="text-xs text-muted-foreground">None</p>
      ) : (
        <ul className="flex flex-col gap-1">
          {ports.map((p) => (
            <li key={p.name} className="flex items-center justify-between gap-2 text-xs">
              <span className="truncate">{p.name}</span>
              <span className="font-port text-muted-foreground">{p.port_type}</span>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function OrganDetails({ contract, organ }: { contract: NodeContract; organ?: OrganMetadata }) {
  const organId = organ?.organ_id ?? contract.organ_id;
  const version = organ?.version ?? contract.organ_version;
  return (
    <Section title="Organ">
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 text-xs">
        <Row label="Organ id" value={organId ?? "Unassigned"} />
        <Row label="Version" value={version != null ? `v${version}` : "—"} />
        <Row label="Family" value={organ?.model_family ?? "—"} />
        <Row label="Features" value={organ ? String(organ.feature_schema.length) : "—"} />
        <Row label="Classes" value={organ ? String(organ.class_ordering.length) : "—"} />
      </dl>
      {organ ? (
        <>
          <ValueList title="Feature_Schema" values={organ.feature_schema} />
          <ValueList title="Class_Ordering" values={organ.class_ordering} />
        </>
      ) : null}
    </Section>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="truncate font-port" title={value}>
        {value}
      </dd>
    </>
  );
}

function ValueList({ title, values }: { title: string; values: string[] }) {
  return (
    <div className="flex flex-col gap-1">
      <h4 className="text-xs text-muted-foreground">{title}</h4>
      <ol aria-label={title} className="flex flex-wrap gap-1">
        {values.map((v, i) => (
          <li key={`${i}-${v}`}>
            <Badge variant="secondary" className="font-port">
              {v}
            </Badge>
          </li>
        ))}
      </ol>
    </div>
  );
}
