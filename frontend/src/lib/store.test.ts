import { NodeChangeset } from "@xyflow/react";
import { beforeEach, describe, expect, it } from "vitest";

import { useGraphStore } from "./store";
import type { GraphRevision } from "./types";

const revision: GraphRevision = {
  revision_id: "r1",
  spec: {
    nodes: [
      { node_id: "src", kind: "Data_Source", inputs: [], outputs: [{ name: "rows", port_type: "TabularFrame" }] },
      { node_id: "prep", kind: "Preprocessor", inputs: [{ name: "rows", port_type: "TabularFrame" }], outputs: [] },
    ],
    edges: [{ edge_id: "e1", source_node: "src", source_port: "rows", target_node: "prep", target_port: "rows" }],
  },
};

const initial = useGraphStore.getState();
beforeEach(() => useGraphStore.setState(initial, true));

describe("graph store", () => {
  it("loads a revision into React Flow nodes and edges", () => {
    useGraphStore.getState().loadRevision(revision);
    const s = useGraphStore.getState();
    expect(s.displayedRevisionId).toBe("r1");
    expect(s.nodes.map((n) => [n.id, n.type, n.data.state])).toEqual([
      ["src", "Data_Source", "Idle"],
      ["prep", "Preprocessor", "Idle"],
    ]);
    expect(s.edges[0]).toMatchObject({ id: "e1", source: "src", sourceHandle: "rows", target: "prep", targetHandle: "rows" });
  });

  it("replaces only the updated node object on a state change", () => {
    useGraphStore.getState().loadRevision(revision);
    const [srcBefore, prepBefore] = useGraphStore.getState().nodes;

    useGraphStore.getState().setNodeState("src", "Failed", "disabled");
    const s = useGraphStore.getState();
    const [srcAfter, prepAfter] = s.nodes;

    expect(srcAfter).not.toBe(srcBefore);
    expect(srcAfter.data).not.toBe(srcBefore.data);
    expect(srcBefore.data.state).toBe("Idle");
    expect(srcAfter.data).toMatchObject({ state: "Failed", failureReason: "disabled" });
    expect(prepAfter).toBe(prepBefore);
    expect(s.nodeStates.src).toBe("Failed");
    expect(s.failureReasons.src).toBe("disabled");

    useGraphStore.getState().setNodeState("src", "Healthy");
    expect(useGraphStore.getState().failureReasons).toEqual({});
  });

  it("keeps node positions across revision reloads", () => {
    useGraphStore.getState().loadRevision(revision);
    useGraphStore.getState().onNodesChange(new NodeChangeset([{ type: "position", id: "prep", position: { x: 5, y: 7 } }]));
    useGraphStore.getState().loadRevision({ ...revision, revision_id: "r2" });
    expect(useGraphStore.getState().nodes[1].position).toEqual({ x: 5, y: 7 });
  });
});
