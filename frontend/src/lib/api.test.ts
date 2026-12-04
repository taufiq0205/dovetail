import { afterEach, describe, expect, it, vi } from "vitest";
import { uploadDataset } from "./api";
const reply = (status: number, body: unknown) => vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
afterEach(() => vi.unstubAllGlobals());
describe("uploadDataset", () => {
  const file = new File(["a,b\n1,2\n"], "d.csv");
  it("sends preset and no label_column for a preset", async () => {
    const fetchMock = reply(200, { warnings: [], rows: 1, feature_count: 1, active: {} });
    vi.stubGlobal("fetch", fetchMock);
    await uploadDataset(file, { preset: "yeast", label_column: "ignored" });
    const form = fetchMock.mock.calls[0][1].body as FormData;
    expect(form.get("preset")).toBe("yeast");
    expect(form.has("label_column")).toBe(false);
    expect(form.get("file")).toBeInstanceOf(File);
  });
  it("maps 422 to errors and 409 to busy", async () => {
    vi.stubGlobal("fetch", reply(422, { errors: [{ code: "c", message: "m" }], warnings: [] }));
    expect(await uploadDataset(file, { label_column: "b" })).toEqual({ ok: false, busy: false, errors: [{ code: "c", message: "m" }], warnings: [] });
    vi.stubGlobal("fetch", reply(409, { detail: "busy" }));
    expect(await uploadDataset(file, { label_column: "b" })).toMatchObject({ ok: false, busy: true });
  });
});
