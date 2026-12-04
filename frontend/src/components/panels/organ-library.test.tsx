import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { DND_MIME, encodeDragPayload } from "@/components/canvas/dnd";
import type { OrganMetadata } from "@/lib/types";
import { ORGAN_LIBRARY_GUIDE } from "@/lib/guide";
import { OrganLibrary } from "./organ-library";

const organ: OrganMetadata = {
  organ_id: "logreg",
  version: 2,
  model_family: "logistic_regression",
  feature_schema: ["a", "b"],
  class_ordering: ["x", "y"],
  artifact_location: "organs/logreg/2",
  availability: "unavailable",
};

describe("OrganLibrary", () => {
  afterEach(cleanup);

  it("lists each organ with id, version, family, status and port types (R2.7)", () => {
    render(<OrganLibrary organs={[organ]} />);
    const item = screen.getByLabelText("Organ logreg version 2");
    expect(item).toHaveTextContent("logreg");
    expect(item).toHaveTextContent("v2");
    expect(item).toHaveTextContent("logistic_regression");
    expect(item).toHaveTextContent("FeatureMatrix");
    expect(item).toHaveTextContent("ClassProbabilities");
    expect(screen.getByLabelText("Status: Failed")).toBeInTheDocument();
    expect(screen.getByText("Candidates appear here after an organ fails.")).toBeInTheDocument();
  });

  it("sets the drag payload for organs and node types (R17.1)", () => {
    render(<OrganLibrary organs={[organ]} />);
    const data = new Map<string, string>();
    const dataTransfer = { setData: (k: string, v: string) => data.set(k, v), effectAllowed: "" };

    fireEvent.dragStart(screen.getByLabelText("Organ logreg version 2"), { dataTransfer });
    expect(data.get(DND_MIME)).toBe(encodeDragPayload({ kind: "Organ_Node", organ }));
    expect(dataTransfer.effectAllowed).toBe("move");

    fireEvent.dragStart(screen.getByLabelText("Node type Combiner"), { dataTransfer });
    expect(data.get(DND_MIME)).toBe(encodeDragPayload({ kind: "Combiner" }));
  });
});
describe("OrganLibrary description", () => {
  afterEach(cleanup);
  it("explains what the library is", () => {
    render(<OrganLibrary organs={[]} />);
    expect(screen.getByText(ORGAN_LIBRARY_GUIDE)).toBeInTheDocument();
  });
});
