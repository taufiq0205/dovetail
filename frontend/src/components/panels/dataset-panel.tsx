"use client";
import { X } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { ApiError, getDatasets, resetDefaultDataset, uploadDataset } from "@/lib/api";
import {
  DATASET_BUSY,
  DATASET_FAILED_HEADING,
  DATASET_LOADED,
  DATASET_LOADED_NEXT,
  DATASET_PANEL_TITLE,
  PRESET_FILE_HINT,
  SWAP_WARNING,
  parseCsvHeader,
} from "@/lib/dataset-copy";
import type { DatasetIssue, DatasetPreset, DatasetsInfo, UploadOutcome } from "@/lib/types";
const fieldClass =
  "h-8 w-full rounded-lg border border-border bg-background px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";
type Result = { kind: "loaded"; warnings: DatasetIssue[] } | { kind: "failed"; errors: DatasetIssue[]; warnings: DatasetIssue[] } | { kind: "busy" };
function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-2">
      <h3 className="text-xs font-medium text-muted-foreground">{title}</h3>
      {children}
    </section>
  );
}
function PresetCard({ preset, selected, pending, onSelect, onSubmit }: {
  preset: DatasetPreset;
  selected: boolean;
  pending: boolean;
  onSelect: () => void;
  onSubmit: (file: File) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const inputId = useId();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (file) onSubmit(file);
  };
  return (
    <li aria-label={preset.name} className="flex flex-col gap-1.5 rounded-md border border-border bg-panel-raised px-2.5 py-2 text-sm">
      <div className="flex items-center gap-2">
        <span className="font-medium">{preset.name}</span>
        <Badge variant="secondary">Tested</Badge>
      </div>
      <p className="text-xs text-muted-foreground">
        {preset.domain} · {preset.rows.toLocaleString()} rows × {preset.features} features · {preset.classes} classes · {preset.license}
      </p>
      {preset.notes.map((n) => (
        <p key={n} className="text-xs text-state-degraded">{n}</p>
      ))}
      <div className="flex items-center gap-2">
        <a href={preset.download_url} target="_blank" rel="noopener noreferrer" aria-label={`Download ${preset.name}`} className="text-xs underline underline-offset-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring">
          Download
        </a>
        <Button size="sm" variant="outline" aria-label={`Use ${preset.name}`} aria-expanded={selected} onClick={onSelect}>
          Use this
        </Button>
      </div>
      {selected && (
        <form onSubmit={submit} className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">{PRESET_FILE_HINT}</p>
          <label htmlFor={inputId} className="text-xs">{preset.name} CSV file</label>
          <input id={inputId} type="file" accept=".csv,text/csv" className={fieldClass} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <Button type="submit" size="sm" disabled={!file || pending}>Load {preset.name}</Button>
        </form>
      )}
    </li>
  );
}
function CustomUpload({ pending, onSubmit }: { pending: boolean; onSubmit: (file: File, label: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [columns, setColumns] = useState<string[]>([]);
  const [label, setLabel] = useState("");
  const fileId = useId();
  const labelId = useId();
  const choose = async (f: File | null) => {
    setFile(f);
    if (!f) return setColumns([]);
    // Header only: the first 64 KB is enough for any realistic first line.
    const cols = parseCsvHeader(await f.slice(0, 65536).text());
    setColumns(cols);
    setLabel(cols.at(-1) ?? "");
  };
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (file && label) onSubmit(file, label);
      }}
    >
      <label htmlFor={fileId} className="text-xs">CSV file</label>
      <input id={fileId} type="file" accept=".csv,text/csv" className={fieldClass} onChange={(e) => void choose(e.target.files?.[0] ?? null)} />
      <label htmlFor={labelId} className="text-xs">Label column (what to predict)</label>
      <select id={labelId} className={fieldClass} value={label} disabled={columns.length === 0} onChange={(e) => setLabel(e.target.value)}>
        {columns.length === 0 && <option value="">Choose a file first</option>}
        {columns.map((c) => (
          <option key={c} value={c}>{c}</option>
        ))}
      </select>
      <Button type="submit" size="sm" disabled={!file || !label || pending}>Load dataset</Button>
    </form>
  );
}
export interface DatasetPanelProps {
  onClose: () => void;
  /** Called after the backend swapped datasets; the caller resets and refetches the session. */
  onChanged: () => void;
}
/** Floating panel for choosing the dataset the demo runs on. */
export function DatasetPanel({ onClose, onChanged }: DatasetPanelProps) {
  const [info, setInfo] = useState<DatasetsInfo | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [presetId, setPresetId] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const rootRef = useRef<HTMLElement>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    rootRef.current?.focus();
  }, []);
  useEffect(() => {
    getDatasets().then(setInfo).catch((e) => setLoadError(e instanceof Error ? e.message : String(e)));
  }, []);
  useEffect(() => {
    resultRef.current?.scrollIntoView?.({ block: "nearest" });
  }, [result]);
  const apply = useCallback((outcome: UploadOutcome) => {
    if (outcome.ok) {
      setInfo((cur) => (cur ? { ...cur, active: outcome.report.active } : cur));
      setResult({ kind: "loaded", warnings: outcome.report.warnings });
      onChanged();
    } else if (outcome.busy) setResult({ kind: "busy" });
    else setResult({ kind: "failed", errors: outcome.errors, warnings: outcome.warnings });
  }, [onChanged]);
  // Never throws to the caller; transport errors show as a failed result.
  const guard = useCallback(async (fn: () => Promise<void>) => {
    setPending(true);
    try {
      await fn();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setResult({ kind: "busy" });
      else setResult({ kind: "failed", errors: [{ code: "request", message: e instanceof Error ? e.message : String(e) }], warnings: [] });
    } finally {
      setPending(false);
    }
  }, []);
  const upload = (file: File, opts: { label_column?: string; preset?: string }) =>
    guard(async () => apply(await uploadDataset(file, opts)));
  const backToDefault = () =>
    guard(async () => {
      const { active } = await resetDefaultDataset();
      setInfo((cur) => (cur ? { ...cur, active } : cur));
      setResult({ kind: "loaded", warnings: [] });
      onChanged();
    });
  const active = info?.active;
  return (
    <section
      ref={rootRef}
      tabIndex={-1}
      aria-labelledby="dataset-panel-title"
      data-region="dataset-panel"
      className="flex flex-col gap-3 p-3 outline-none"
      onKeyDown={(e) => e.key === "Escape" && onClose()}
    >
      <div className="flex items-center justify-between">
        <h2 id="dataset-panel-title" className="text-sm font-semibold">{DATASET_PANEL_TITLE}</h2>
        <Button variant="ghost" size="icon-sm" aria-label="Close dataset panel" onClick={onClose}>
          <X aria-hidden />
        </Button>
      </div>
      {loadError && <p role="alert" className="text-xs text-destructive">{loadError}</p>}
      {active && (
        <div className="flex flex-col gap-2">
          <p className="text-sm">
            Using: <span className="font-medium">{active.name}</span> · {active.rows.toLocaleString()} rows · {active.features} features · {active.classes.length} classes
          </p>
          {active.source !== "bundled" && (
            <Button size="sm" variant="outline" className="self-start" disabled={pending} onClick={() => void backToDefault()}>
              Back to Dry Bean
            </Button>
          )}
        </div>
      )}
      <p className="text-xs text-muted-foreground">{SWAP_WARNING}</p>
      {info && (
        <>
          <Separator />
          <Section title="What fits Dovetail">
            <ul className="list-disc pl-4 text-xs">
              {info.limits.rules.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
            <p className="text-xs text-muted-foreground">{info.limits.demo_note}</p>
          </Section>
          <Separator />
          <Section title="Suggested datasets">
            <ul className="flex flex-col gap-2">
              {info.presets.map((p) => (
                <PresetCard
                  key={p.id}
                  preset={p}
                  selected={presetId === p.id}
                  pending={pending}
                  onSelect={() => setPresetId((cur) => (cur === p.id ? null : p.id))}
                  onSubmit={(file) => void upload(file, { preset: p.id })}
                />
              ))}
            </ul>
          </Section>
          <Separator />
          <Section title="Upload your own CSV">
            <CustomUpload pending={pending} onSubmit={(file, label_column) => void upload(file, { label_column })} />
          </Section>
        </>
      )}
      <div ref={resultRef} aria-live="polite">
        {result?.kind === "loaded" && (
          <div className="flex flex-col gap-1 text-xs">
            <p className="font-medium text-state-healthy">{DATASET_LOADED}</p>
            <p className="text-muted-foreground">{DATASET_LOADED_NEXT}</p>
            <Warnings items={result.warnings} />
          </div>
        )}
        {result?.kind === "failed" && (
          <div className="flex flex-col gap-1 text-xs">
            <p className="font-medium text-destructive">{DATASET_FAILED_HEADING}</p>
            <ul className="list-disc pl-4 text-destructive">
              {result.errors.map((e, i) => (
                <li key={`${e.code}-${i}`}>{e.message}</li>
              ))}
            </ul>
            <Warnings items={result.warnings} />
          </div>
        )}
        {result?.kind === "busy" && <p className="text-xs text-destructive">{DATASET_BUSY}</p>}
      </div>
    </section>
  );
}
function Warnings({ items }: { items: DatasetIssue[] }) {
  if (items.length === 0) return null;
  return (
    <ul className="list-disc pl-4 text-state-degraded">
      {items.map((w, i) => (
        <li key={`${w.code}-${i}`}>{w.message}</li>
      ))}
    </ul>
  );
}
