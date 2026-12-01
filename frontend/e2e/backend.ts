import { spawn, type ChildProcess } from "node:child_process";
import { cpSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

export const API_PORT = 8765;
export const API = `http://127.0.0.1:${API_PORT}`;
const ROOT = path.resolve(__dirname, "../..");
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

type Port = { name: string; port_type: string };
const port = (name: string, port_type: string): Port => ({ name, port_type });
const edge = (edge_id: string, s: string, sp: string, t: string, tp: string) => ({
  edge_id, source_node: s, source_port: sp, target_node: t, target_port: tp,
});

export async function api<T = unknown>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API}${url}`, {
    method,
    headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${method} ${url} -> ${res.status} ${await res.text()}`);
  return (await res.json()) as T;
}

/** Backend on a temporary data directory seeded with a copy of data/scenario. */
export class Backend {
  private dir = mkdtempSync(path.join(tmpdir(), "dovetail-e2e-"));
  private proc: ChildProcess | null = null;
  constructor() {
    cpSync(path.join(ROOT, "data", "scenario"), path.join(this.dir, "scenario"), { recursive: true });
  }
  async start() {
    this.proc = spawn("uv", ["run", "dovetail-api"], {
      cwd: path.join(ROOT, "backend"),
      stdio: "ignore",
      env: {
        ...process.env,
        DOVETAIL_DATA_DIR: this.dir,
        DOVETAIL_PORT: String(API_PORT),
        DOVETAIL_FRONTEND_ORIGIN: "http://127.0.0.1:3100",
      },
    });
    for (let i = 0; i < 120; i++) {
      try {
        if ((await fetch(`${API}/organs`)).ok) return;
      } catch {
        // not listening yet
      }
      await sleep(500);
    }
    throw new Error("backend did not start");
  }
  async stop() {
    const p = this.proc;
    this.proc = null;
    if (!p || p.exitCode !== null) return;
    const exited = new Promise<void>((r) => p.once("exit", () => r()));
    p.kill("SIGTERM");
    const killer = setTimeout(() => p.kill("SIGKILL"), 5000);
    await exited;
    clearTimeout(killer);
  }
  cleanup() {
    rmSync(this.dir, { recursive: true, force: true });
  }
}

export type Seed = { full: string; single: string; organs: string[] };

/**
 * Loads the scenario, trains the base organs once, submits two revisions and activates `full`.
 * `full`: source, preprocessor, three organs, combiner, output. `single`: source, preprocessor, one organ, output.
 */
export async function seed(): Promise<Seed> {
  await api("POST", "/scenario/load");
  let organs = await api<{ organ_id: string; version: number }[]>("GET", "/organs");
  if (organs.length === 0) organs = await api("POST", "/organs/train-base");
  const src = { node_id: "src", kind: "Data_Source", inputs: [], outputs: [port("out", "TabularFrame")] };
  const pre = {
    node_id: "pre", kind: "Preprocessor",
    inputs: [port("in", "TabularFrame")], outputs: [port("out", "FeatureMatrix")],
  };
  const out = { node_id: "out", kind: "Output", inputs: [port("in", "ClassProbabilities")], outputs: [] };
  const organ = (o: { organ_id: string; version: number }) => ({
    node_id: o.organ_id, kind: "Organ_Node", organ_id: o.organ_id, organ_version: o.version,
    inputs: [port("in", "FeatureMatrix")], outputs: [port("out", "ClassProbabilities")],
  });
  const cmb = {
    node_id: "cmb", kind: "Combiner",
    inputs: organs.map((_, i) => port(`in${i}`, "ClassProbabilities")),
    outputs: [port("out", "ClassProbabilities")],
  };
  const full = {
    nodes: [src, pre, ...organs.map(organ), cmb, out],
    edges: [
      edge("e0", "src", "out", "pre", "in"),
      edge("e9", "cmb", "out", "out", "in"),
      ...organs.flatMap((o, i) => [
        edge(`a${i}`, "pre", "out", o.organ_id, "in"),
        edge(`b${i}`, o.organ_id, "out", "cmb", `in${i}`),
      ]),
    ],
  };
  const first = organs[0];
  const single = {
    nodes: [src, pre, organ(first), out],
    edges: [
      edge("e0", "src", "out", "pre", "in"),
      edge("e1", "pre", "out", first.organ_id, "in"),
      edge("e2", first.organ_id, "out", "out", "in"),
    ],
  };
  const submit = async (g: unknown) => (await api<{ revision_id: string }>("POST", "/graph", g)).revision_id;
  const ids = { full: await submit(full), single: await submit(single), organs: organs.map((o) => o.organ_id) };
  await api("POST", `/graph/${ids.full}/activate`);
  return ids;
}
