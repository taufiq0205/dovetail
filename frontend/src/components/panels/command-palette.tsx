"use client";

import { useId, useState } from "react";
import { cn } from "cn";

export interface PaletteAction {
  label: string;
  onSelect: () => void;
  disabled?: boolean;
}

/** Case-insensitive substring match, order preserved (R3.5). */
export function filterActions(actions: readonly PaletteAction[], query: string): PaletteAction[] {
  const q = query.trim().toLowerCase();
  return actions.filter((a) => a.label.toLowerCase().includes(q));
}

/** Arrow-key highlight move, clamped to the list (R3.8). Returns 0 for an empty list. */
export function moveHighlight(index: number, delta: number, length: number): number {
  return length === 0 ? 0 : Math.min(length - 1, Math.max(0, index + delta));
}

export function CommandPalette({
  open,
  onClose,
  actions,
}: {
  open: boolean;
  onClose: () => void;
  actions: PaletteAction[];
}) {
  const [query, setQuery] = useState("");
  const [highlight, setHighlight] = useState(0);
  const listId = useId();

  if (!open) return null;

  const matches = filterActions(actions, query);
  const optionId = (i: number) => `${listId}-option-${i}`;

  const run = (action: PaletteAction | undefined) => {
    if (!action || action.disabled) return;
    action.onSelect();
    onClose();
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlight((h) => moveHighlight(h, 1, matches.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) => moveHighlight(h, -1, matches.length));
    } else if (e.key === "Enter") {
      e.preventDefault();
      run(matches[highlight]);
    } else if (e.key === "Escape") {
      onClose();
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 pt-[15vh] animate-in fade-in"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Actions"
        className="surface-float w-full max-w-md overflow-hidden rounded-lg border bg-popover text-popover-foreground shadow-lg animate-in fade-in zoom-in-95 slide-in-from-top-2"
        onClick={(e) => e.stopPropagation()}
      >
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls={listId}
          aria-activedescendant={matches.length > 0 ? optionId(highlight) : undefined}
          aria-label="Search actions"
          placeholder="Type an action…"
          className="w-full border-b bg-transparent px-3 py-2 text-sm outline-none"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setHighlight(0);
          }}
          onKeyDown={onKeyDown}
        />
        <ul id={listId} role="listbox" aria-label="Actions" className="max-h-72 overflow-auto p-1">
          {matches.map((a, i) => (
            <li
              key={a.label}
              id={optionId(i)}
              role="option"
              aria-selected={i === highlight}
              aria-disabled={a.disabled ?? false}
              className={cn(
                "cursor-pointer rounded px-2 py-1.5 text-sm",
                i === highlight && "bg-accent text-accent-foreground",
                a.disabled && "cursor-not-allowed opacity-50",
              )}
              onMouseEnter={() => setHighlight(i)}
              onClick={() => run(a)}
            >
              {a.label}
            </li>
          ))}
          {matches.length === 0 && (
            <li role="presentation" className="px-2 py-1.5 text-sm text-muted-foreground">
              No matching actions
            </li>
          )}
        </ul>
      </div>
    </div>
  );
}
