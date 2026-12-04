"use client";

import { useReactFlow } from "@xyflow/react";
import { History, Maximize, Plus, type LucideIcon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { EVENT_LOG_GUIDE, ORGAN_LIBRARY_GUIDE } from "@/lib/guide";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

interface AppShellProps {
  topBar: ReactNode; // renders its own absolutely positioned pieces
  organLibrary: ReactNode;
  canvas: ReactNode;
  inspector: ReactNode; // renders null when nothing is selected
  eventLog: ReactNode;
  recovery: ReactNode;
  /** Floating dataset panel; replaces the library/history panel while present. */
  datasetPanel?: ReactNode;
  /** Presenter notes strip; docked bottom center between the zoom controls and the Recovery card. */
  presenterNotes?: ReactNode;
  /** Top-center pill shown while presenter mode is on. */
  presenterBadge?: ReactNode;
}

type Tool = "library" | "history" | null;

function ToolButton({ label, hint, icon: Icon, active, onClick }: { label: string; hint?: string; icon: LucideIcon; active?: boolean; onClick: () => void }) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <button
            type="button"
            aria-label={label}
            aria-pressed={active}
            onClick={onClick}
            className="grid size-9 place-items-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring aria-pressed:bg-accent aria-pressed:text-foreground"
          >
            <Icon className="size-4" aria-hidden />
          </button>
        }
      />
      <TooltipContent side="right" className="max-w-56 whitespace-normal">{hint ? `${label}: ${hint}` : label}</TooltipContent>
    </Tooltip>
  );
}

/** Full-viewport canvas with floating chrome. */
export function AppShell({ topBar, organLibrary, canvas, inspector, eventLog, recovery, datasetPanel, presenterNotes, presenterBadge }: AppShellProps) {
  const [tool, setTool] = useState<Tool>(null);
  const { fitView } = useReactFlow();
  const toggle = (t: Exclude<Tool, null>) => setTool((cur) => (cur === t ? null : t));
  return (
    <div className="relative h-screen w-screen overflow-hidden bg-background text-foreground">
      <main data-region="canvas" className="absolute inset-0">
        {canvas}
      </main>
      {topBar}
      <nav data-region="toolbar" aria-label="Canvas tools" className="surface-float absolute left-4 top-1/2 flex -translate-y-1/2 flex-col gap-1 p-1">
        <ToolButton label="Add node" hint={ORGAN_LIBRARY_GUIDE} icon={Plus} active={tool === "library"} onClick={() => toggle("library")} />
        <ToolButton label="Event history" hint={EVENT_LOG_GUIDE} icon={History} active={tool === "history"} onClick={() => toggle("history")} />
        <ToolButton label="Fit view" icon={Maximize} onClick={() => void fitView()} />
      </nav>
      {datasetPanel ? (
        <div className="surface-float absolute left-16 top-1/2 max-h-[80vh] w-80 -translate-y-1/2 overflow-y-auto animate-in fade-in slide-in-from-left-2 duration-200">
          {datasetPanel}
        </div>
      ) : tool && (
        <div
          key={tool}
          data-region={tool === "library" ? "organ-library" : "event-panel"}
          className="surface-float absolute left-16 top-1/2 max-h-[70vh] w-72 -translate-y-1/2 overflow-y-auto animate-in fade-in slide-in-from-left-2 duration-200"
        >
          {tool === "library" ? organLibrary : eventLog}
        </div>
      )}
      {presenterBadge}
      {presenterNotes && (
        <div data-region="presenter-notes" className="absolute bottom-4 left-1/2 w-[max(18rem,min(44rem,calc(100vw-40rem)))] -translate-x-1/2">
          {presenterNotes}
        </div>
      )}
      <div className="pointer-events-none absolute bottom-4 right-4 top-16 flex flex-col items-end justify-end gap-4">
        <div className="pointer-events-auto flex min-h-0 flex-col">{inspector}</div>
        <section data-region="recovery" className="pointer-events-auto shrink-0">
          {recovery}
        </section>
      </div>
    </div>
  );
}
