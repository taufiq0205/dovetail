import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import type { ActiveDataset, DatasetsInfo } from "@/lib/types";
import { DatasetPanel } from "./dataset-panel";
const api = vi.hoisted(() => ({ getDatasets: vi.fn(), uploadDataset: vi.fn(), resetDefaultDataset: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
const bundled: ActiveDataset = { dataset_id: "b", name: "Dry Bean", source: "bundled", rows: 13611, features: 16, classes: ["A", "B"], label_column: "Class" };
const info = (active: ActiveDataset = bundled): DatasetsInfo => ({
  presets: [
    { id: "yeast", name: "Yeast", domain: "Biology", rows: 1484, features: 8, classes: 10, license: "CC BY 4.0", download_url: "https://example.org/yeast.zip", label_column: "site", verified_score: 0.58, notes: ["Reconstruction recovers almost nothing here."] },
  ],
  limits: { min_rows: 100, max_rows: 20000, max_features: 50, min_classes: 2, max_upload_mb: 10, rules: ["Feature columns must be numbers."], demo_note: "The demo may stop on a valid file." },
  active,
});
const csv = (text = "a,b,\"my label\"\n1,2,x\n") => new File([text], "data.csv", { type: "text/csv" });
const okReport = { warnings: [{ code: "w", message: "Few rows" }], rows: 200, feature_count: 2, active: { ...bundled, name: "Yeast", source: "preset" as const } };
function setup(active?: ActiveDataset) {
  api.getDatasets.mockResolvedValue(info(active));
  const onChanged = vi.fn();
  render(<DatasetPanel onClose={() => {}} onChanged={onChanged} />);
  return { onChanged };
}
beforeEach(() => vi.resetAllMocks());
describe("DatasetPanel", () => {
  it("renders the active dataset, limits and presets, and hides reset for the bundled set", async () => {
    setup();
    expect(await screen.findByText(/Using:/)).toHaveTextContent("Using: Dry Bean · 13,611 rows · 16 features · 2 classes");
    expect(screen.getByText("Feature columns must be numbers.")).toBeInTheDocument();
    expect(screen.getByText("The demo may stop on a valid file.")).toBeInTheDocument();
    expect(screen.getByText("Tested")).toBeInTheDocument();
    expect(screen.getByText("Reconstruction recovers almost nothing here.")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Download Yeast" });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.queryByRole("button", { name: "Back to Dry Bean" })).toBeNull();
  });
  it("shows Back to Dry Bean for a non-bundled set and resets", async () => {
    api.resetDefaultDataset.mockResolvedValue({ active: bundled });
    const { onChanged } = setup({ ...bundled, name: "Yeast", source: "preset" });
    await userEvent.click(await screen.findByRole("button", { name: "Back to Dry Bean" }));
    await waitFor(() => expect(onChanged).toHaveBeenCalledOnce());
    expect(await screen.findByText("Dataset loaded")).toBeInTheDocument();
  });
  it("uploads a custom CSV with the chosen label column, then reports success and warnings", async () => {
    api.uploadDataset.mockResolvedValue({ ok: true, report: okReport });
    const { onChanged } = setup();
    await userEvent.upload(await screen.findByLabelText("CSV file"), csv());
    const select = screen.getByLabelText(/Label column/);
    await waitFor(() => expect(select).toHaveValue("my label"));
    await userEvent.click(screen.getByRole("button", { name: "Load dataset" }));
    await waitFor(() => expect(api.uploadDataset).toHaveBeenCalledWith(expect.any(File), { label_column: "my label" }));
    expect(await screen.findByText("Dataset loaded")).toBeInTheDocument();
    expect(screen.getByText("Few rows")).toBeInTheDocument();
    expect(onChanged).toHaveBeenCalledOnce();
    expect(screen.getByText(/Using:/)).toHaveTextContent("Yeast");
  });
  it("sends the preset id for a preset upload", async () => {
    api.uploadDataset.mockResolvedValue({ ok: true, report: okReport });
    setup();
    await userEvent.click(await screen.findByRole("button", { name: "Use Yeast" }));
    expect(screen.getByText(/BRING_YOUR_OWN_DATASET.md/)).toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("Yeast CSV file"), csv());
    await userEvent.click(screen.getByRole("button", { name: "Load Yeast" }));
    await waitFor(() => expect(api.uploadDataset).toHaveBeenCalledWith(expect.any(File), { preset: "yeast" }));
  });
  it("lists every 422 error under a plain heading and does not refresh", async () => {
    api.uploadDataset.mockResolvedValue({ ok: false, busy: false, warnings: [], errors: [{ code: "x", message: "Column a is text" }, { code: "y", message: "Too few rows" }] });
    const { onChanged } = setup();
    await userEvent.upload(await screen.findByLabelText("CSV file"), csv());
    await waitFor(() => expect(screen.getByLabelText(/Label column/)).toHaveValue("my label"));
    await userEvent.click(screen.getByRole("button", { name: "Load dataset" }));
    expect(await screen.findByText("Your file needs changes")).toBeInTheDocument();
    expect(screen.getByText("Column a is text")).toBeInTheDocument();
    expect(screen.getByText("Too few rows")).toBeInTheDocument();
    expect(onChanged).not.toHaveBeenCalled();
  });
  it("shows the busy message on 409", async () => {
    api.uploadDataset.mockRejectedValue(new ApiError(409, null));
    setup();
    await userEvent.upload(await screen.findByLabelText("CSV file"), csv());
    await waitFor(() => expect(screen.getByLabelText(/Label column/)).toHaveValue("my label"));
    await userEvent.click(screen.getByRole("button", { name: "Load dataset" }));
    expect(await screen.findByText("A run is in progress; wait for it to finish.")).toBeInTheDocument();
  });
});
