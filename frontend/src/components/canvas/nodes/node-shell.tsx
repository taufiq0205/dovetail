import type { ReactNode } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { cn } from "cn";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { NodeContract, NodeKind, NodeState, Port } from "@/lib/types";

import { StatusBadge } from "../status-badge";

/** Everything a canvas node renders comes in through React Flow `data`, never the store. */
export type DovetailNodeData = {
  contract: NodeContract;
  state: NodeState;
  /** Organ_Node only: model family from the Organ_Registry. */
  modelFamily?: string;
  /** Combiner only: upstream inputs that delivered output in the latest run. */
  liveInputs?: number;
};

export type DovetailNode = Node<DovetailNodeData, NodeKind>;
export type DovetailNodeProps = NodeProps<DovetailNode>;

function PortRow({ port, type }: { port: Port; type: "target" | "source" }) {
  const isInput = type === "target";
  return (
    <div className={cn("relative flex px-3 py-0.5", isInput ? "justify-start" : "justify-end")}>
      <Handle
        id={port.name}
        type={type}
        position={isInput ? Position.Left : Position.Right}
        aria-label={`${isInput ? "Input" : "Output"} ${port.name}: ${port.port_type}`}
      />
      <span className="font-port text-[11px] text-muted-foreground" title={port.name}>
        {port.port_type}
      </span>
    </div>
  );
}

/** Shared node frame: title, status badge, kind-specific body, then typed ports. */
export function NodeShell({
  title,
  data,
  selected,
  children,
}: {
  title: string;
  data: DovetailNodeData;
  selected?: boolean;
  children?: ReactNode;
}) {
  const { contract, state } = data;
  return (
    <Card
      size="sm"
      data-node-kind={contract.kind}
      className={cn("min-w-48 gap-2 overflow-visible bg-panel", selected && "ring-2 ring-ring")}
    >
      <CardHeader className="grid-cols-[1fr_auto] items-center gap-2">
        <CardTitle className="truncate text-sm">{title}</CardTitle>
        <StatusBadge state={state} />
      </CardHeader>
      <CardContent className="flex flex-col gap-0.5 px-0">
        {children && <div className="px-3 pb-1 text-xs text-muted-foreground">{children}</div>}
        {contract.inputs.map((p) => (
          <PortRow key={`in-${p.name}`} port={p} type="target" />
        ))}
        {contract.outputs.map((p) => (
          <PortRow key={`out-${p.name}`} port={p} type="source" />
        ))}
      </CardContent>
    </Card>
  );
}
