import type { ReactNode } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import { cn } from "cn";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { GraphNode, GraphNodeData } from "@/lib/store";
import type { Port } from "@/lib/types";

import { StatusBadge } from "../status-badge";

/** Everything a canvas node renders comes in through React Flow `data`, never the store. */
export type DovetailNodeData = GraphNodeData;
export type DovetailNode = GraphNode;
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
      className={cn(
        "node-enter min-w-44 gap-2 overflow-visible rounded-lg border border-border bg-panel-raised transition-[border-color,box-shadow,translate] duration-200 hover:-translate-y-0.5 animate-in fade-in slide-in-from-bottom-2 fill-mode-both",
        selected && "border-ring shadow-[0_0_0_4px_color-mix(in_oklab,var(--ring)_15%,transparent)]",
      )}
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
