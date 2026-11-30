import type { NodeTypes } from "@xyflow/react";

import type { NodeKind } from "@/lib/types";

import {
  CombinerNode,
  DataSourceNode,
  OrganNode,
  OutputNode,
  PreprocessorNode,
} from "./nodes/kind-nodes";

/** Module-level so React Flow never sees a new reference; keys are NodeKind values. */
export const nodeTypes = {
  Data_Source: DataSourceNode,
  Preprocessor: PreprocessorNode,
  Organ_Node: OrganNode,
  Combiner: CombinerNode,
  Output: OutputNode,
} satisfies Record<NodeKind, NodeTypes[string]>;
