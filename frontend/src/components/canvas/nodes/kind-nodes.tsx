import { memo } from "react";

import { NodeShell, type DovetailNodeProps } from "./node-shell";

export const DataSourceNode = memo(function DataSourceNode({ data, selected }: DovetailNodeProps) {
  return <NodeShell title="Data Source" data={data} selected={selected} />;
});

export const PreprocessorNode = memo(function PreprocessorNode({ data, selected }: DovetailNodeProps) {
  return <NodeShell title="Preprocessor" data={data} selected={selected} />;
});

export const OrganNode = memo(function OrganNode({ data, selected }: DovetailNodeProps) {
  const { organ_id, organ_version } = data.contract;
  return (
    <NodeShell title="Organ" data={data} selected={selected}>
      <div className="font-port text-foreground">
        {organ_id ?? "unassigned"} <span className="text-muted-foreground">v{organ_version ?? "?"}</span>
      </div>
      <div>{data.modelFamily ?? "unknown family"}</div>
    </NodeShell>
  );
});

export const CombinerNode = memo(function CombinerNode({ data, selected }: DovetailNodeProps) {
  const total = data.contract.inputs.length;
  return (
    <NodeShell title="Combiner" data={data} selected={selected}>
      {data.liveInputs ?? total} of {total} in
    </NodeShell>
  );
});

export const OutputNode = memo(function OutputNode({ data, selected }: DovetailNodeProps) {
  return <NodeShell title="Output" data={data} selected={selected} />;
});
