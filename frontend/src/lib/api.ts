import { API_URL } from "./config";
import type {
  Comparison,
  GraphRevision,
  GraphSpec,
  OrganMetadata,
  RunResult,
  ScenarioLoaded,
  SchemaViolation,
  Split,
  SubmitGraphResult,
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
