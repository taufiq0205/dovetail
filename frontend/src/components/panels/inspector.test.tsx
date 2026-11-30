import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { NodeContract, OrganMetadata } from "@/lib/types";
import { Inspector } from "./inspector";

const contract: NodeContract = {
  node_id: "organ-1",
  kind: "Organ_Node",
  inputs: [{ name: "features", port_type: "FeatureMatrix" }],
  outputs: [{ name: "probabilities", port_type: "ClassProbabilities" }],
  organ_id: "logreg",
  organ_version: 1,
};

const organ: OrganMetadata = {
  organ_id: "logreg",
  version: 1,
  model_family: "logistic_regression",
  feature_schema: ["sepal_length", "sepal_width", "petal_length"],
  class_ordering: ["setosa", "versicolor"],
  artifact_location: "organs/logreg/1",
  availability: "available",
};

describe("Inspector", () => {
  it("shows contract ports, organ metadata, state badge and failure reason (R17.6)", () => {
    render(
      <Inspector
        node={{ contract, state: "Failed", failureReason: "Artifact missing" }}
        organ={organ}
      />,
    );
    expect(screen.getByRole("heading", { name: "organ-1" })).toBeInTheDocument();
    expect(screen.getByLabelText("Status: Failed")).toHaveTextContent("Failed");
    expect(screen.getByRole("alert")).toHaveTextContent("Artifact missing");

    expect(screen.getByText("features")).toBeInTheDocument();
    expect(screen.getByText("FeatureMatrix")).toBeInTheDocument();
    expect(screen.getByText("probabilities")).toBeInTheDocument();
    expect(screen.getByText("ClassProbabilities")).toBeInTheDocument();

    expect(screen.getByText("Features").nextElementSibling).toHaveTextContent("3");
    expect(screen.getByText("Classes").nextElementSibling).toHaveTextContent("2");
    expect(screen.getByText("logistic_regression")).toBeInTheDocument();
    expect(screen.getByText("v1")).toBeInTheDocument();

    const schema = within(screen.getByRole("list", { name: "Feature_Schema" }));
    expect(schema.getAllByRole("listitem").map((li) => li.textContent)).toEqual(
      organ.feature_schema,
    );
    const classes = within(screen.getByRole("list", { name: "Class_Ordering" }));
    expect(classes.getAllByRole("listitem").map((li) => li.textContent)).toEqual(
      organ.class_ordering,
    );
  });

  it("omits organ details and failure reason for a healthy non-organ node", () => {
    render(
      <Inspector
        node={{
          contract: { node_id: "out", kind: "Output", inputs: [], outputs: [] },
          state: "Healthy",
        }}
      />,
    );
    expect(screen.getByLabelText("Status: Healthy")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText("Organ")).not.toBeInTheDocument();
  });

  it("prompts for a selection when no node is selected", () => {
    render(<Inspector node={null} />);
    expect(screen.getByText("Select a node to inspect it.")).toBeInTheDocument();
  });
});
