import { API_URL } from "./config";
import type {
  ActiveDataset,
  Comparison,
  DatasetIssue,
  DatasetsInfo,
  DemoCheckFailure,
  DemoRunResult,
  DemoStepOutcome,
  DemoStepResponse,
  DemoStepFailure,
  DemoStepResult,
  Examples,
  GraphRevision,
  GraphSpec,
  IncompatibleDetail,
  OrganMetadata,
  ReconstructResult,
  ReconstructionOutcome,
  ReconstructionActivation,
  HistoryShortfall,
  RunResult,
  ScenarioLoaded,
  SchemaViolation,
  Split,
  SubmitGraphResult,
  TransplantMode,
  TransplantRequest,
  TransplantResult,
  UploadOutcome,
  UploadReport,
  ValidationError,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {
    super(`API ${status}: ${JSON.stringify(body)}`);
  }
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_URL}${path}`, {
    ...init,
    headers: init?.body ? { "Content-Type": "application/json" } : undefined,
  });
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await send(path, init);
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, body);
  return body as T;
}

const post = (body?: unknown) =>
  ({ method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }) satisfies RequestInit;

export const loadScenario = () => json<ScenarioLoaded>("/scenario/load", post());
export const trainBaseOrgans = () => json<OrganMetadata[]>("/organs/train-base", { method: "POST" });
export const listOrgans = () => json<OrganMetadata[]>("/organs");

/** 201 gives a revision id; 422 gives ordered errors; anything else throws. */
export async function submitGraph(spec: GraphSpec): Promise<SubmitGraphResult> {
  const res = await send("/graph", post(spec));
  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return { ok: true, revision_id: (body as { revision_id: string }).revision_id };
  if (res.status === 422) {
    const { errors } = body as { errors: (ValidationError | SchemaViolation)[] };
    return { ok: false, errors };
  }
  throw new ApiError(res.status, body);
}

export const activateGraph = (id: string) =>
  json<{ active_revision_id: string }>(`/graph/${encodeURIComponent(id)}/activate`, { method: "POST" });
export const getGraph = (id: string) => json<GraphRevision>(`/graph/${encodeURIComponent(id)}`);
export const getActiveGraph = () => json<GraphRevision>("/graph/active");

export const startRun = (split: Split = "test") => json<RunResult>("/runs", post({ split }));
export const getRun = (id: string) => json<RunResult>(`/runs/${encodeURIComponent(id)}`);
export const getComparison = () => json<Comparison>("/comparison");

export interface RestoreRequest {
  node_id?: string;
  organ_id?: string;
  version?: number;
}
export const disableNode = (node_id: string) =>
  json<{ disabled_nodes: string[] }>("/failures/disable-node", post({ node_id }));
export const makeArtifactUnavailable = (organ_id: string, version: number, node_id?: string) =>
  json<{ organ_id: string; version: number; availability: "unavailable" }>(
    "/failures/unavailable-artifact",
    post({ organ_id, version, node_id }),
  );
export const restoreFailure = (req: RestoreRequest) =>
  json<{ disabled_nodes: string[] }>("/failures/restore", post(req));
export const rollback = () => json<{ active_revision_id: string }>("/rollback", post());

export const trainCandidate = (node_id: string) =>
  json<OrganMetadata>("/organs/train-candidate", post({ node_id }));

/** 422 becomes `{ ok: false, incompatible }` so the caller can show missing features and classes. */
export async function transplant<M extends TransplantMode>(
  req: TransplantRequest,
  mode: M,
): Promise<TransplantResult<M>> {
  const res = await send("/transplant", post({ ...req, mode }));
  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return { ok: true, result: body as TransplantResult<M> extends { ok: true; result: infer R } ? R : never };
  if (res.status === 422) {
    const { detail } = body as { detail: IncompatibleDetail | string };
    const incompatible: IncompatibleDetail =
      typeof detail === "string" ? { detail, missing_features: [], mismatched_classes: [] } : detail;
    return { ok: false, incompatible };
  }
  throw new ApiError(res.status, body);
}

/** 422 becomes `{ ok: false, shortfall }` so the caller can show history count vs minimum. */
export async function reconstruct(organ_id: string, version: number): Promise<ReconstructResult> {
  const res = await send("/reconstruct", post({ organ_id, version }));
  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return { ok: true, outcome: body as ReconstructionOutcome };
  if (res.status === 422) return { ok: false, shortfall: (body as { detail: HistoryShortfall }).detail };
  throw new ApiError(res.status, body);
}
export const activateReconstruction = (id: string) =>
  json<ReconstructionActivation>(`/reconstruct/${encodeURIComponent(id)}/activate`, post());

/** 409 becomes `{ ok: false, failure }` so the caller can show the failed check. */
export async function runDemo(): Promise<DemoRunResult> {
  const res = await send("/demo/run", post());
  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return { ok: true, steps: (body as { steps: DemoStepResult[] }).steps };
  if (res.status === 409) return { ok: false, failure: body as DemoCheckFailure };
  throw new ApiError(res.status, body);
}
export const resetDemo = () => json<{ active_revision_id: string }>("/demo/reset", post());
/** 409 (sequence complete or failed check) becomes `{ ok: false, failure }`. */
export async function stepDemo(): Promise<DemoStepOutcome> {
  const res = await send("/demo/step", post());
  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return { ok: true, result: body as DemoStepResponse };
  if (res.status === 409) return { ok: false, failure: body as DemoStepFailure };
  throw new ApiError(res.status, body);
}
export const getExamples = () => json<Examples>("/comparison/examples");

export const getDatasets = () => json<DatasetsInfo>("/scenario/datasets");
export const resetDefaultDataset = () => json<{ active: ActiveDataset }>("/scenario/reset-default", post());
/** Multipart upload. 422 and 413 carry `errors`; 409 (run in progress) becomes `busy`. Without `send`, so the browser sets the multipart boundary. */
export async function uploadDataset(file: File, opts: { label_column?: string; preset?: string }): Promise<UploadOutcome> {
  const form = new FormData();
  form.append("file", file);
  // With a preset the backend ignores label_column, so send only one of them.
  if (opts.preset) form.append("preset", opts.preset);
  else if (opts.label_column) form.append("label_column", opts.label_column);
  const res = await fetch(`${API_URL}/scenario/upload`, { method: "POST", body: form });
  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return { ok: true, report: body as UploadReport };
  if (res.status === 409) return { ok: false, busy: true, errors: [], warnings: [] };
  if (res.status === 422 || res.status === 413) {
    const { errors = [], warnings = [] } = (body ?? {}) as { errors?: DatasetIssue[]; warnings?: DatasetIssue[] };
    return { ok: false, busy: false, errors, warnings };
  }
  throw new ApiError(res.status, body);
}
