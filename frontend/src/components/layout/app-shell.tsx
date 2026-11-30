import type { ReactNode } from "react";

interface AppShellProps {
  topBar: ReactNode;
  organLibrary: ReactNode;
  canvas: ReactNode;
  inspector: ReactNode;
  eventPanel: ReactNode;
}

/** Five-region single-screen grid; designed for viewports >= 1280 px. */
export function AppShell({ topBar, organLibrary, canvas, inspector, eventPanel }: AppShellProps) {
  return (
    <div className="grid h-screen min-w-[1280px] grid-cols-[240px_minmax(0,1fr)_320px] grid-rows-[auto_minmax(0,1fr)_220px] overflow-hidden bg-background text-foreground">
      <header data-region="top-bar" className="col-span-3 border-b border-border bg-panel">
        {topBar}
      </header>
      <aside data-region="organ-library" className="overflow-y-auto border-r border-border bg-panel">
        {organLibrary}
      </aside>
      <main data-region="canvas" className="relative min-h-0 min-w-0 bg-background">
        {canvas}
      </main>
      <aside data-region="inspector" className="overflow-y-auto border-l border-border bg-panel">
        {inspector}
      </aside>
      <section data-region="event-panel" className="col-span-3 overflow-y-auto border-t border-border bg-panel">
        {eventPanel}
      </section>
    </div>
  );
}
