// Wording for the "Use different dataset" panel. Limits, rules and notes come from the backend, not from here.
export const DATASET_PANEL_TITLE = "Use different dataset";
export const DATASET_BUSY = "A run is in progress; wait for it to finish.";
export const DATASET_FAILED_HEADING = "Your file needs changes";
export const DATASET_LOADED = "Dataset loaded";
export const DATASET_LOADED_NEXT = "The canvas is empty. Use Step demo or Run all to continue.";
export const PRESET_FILE_HINT =
  "Downloads from UCI are zip files. The file you upload must be a CSV; see the conversion section of BRING_YOUR_OWN_DATASET.md.";
export const SWAP_WARNING = "Loading a dataset clears the canvas, event log and demo progress.";

/** First line of a CSV as column names. Handles a BOM and quoted names; not multi-line headers. */
export function parseCsvHeader(text: string): string[] {
  const line = text.replace(/^\uFEFF/, "").split(/\r?\n/, 1)[0];
  const cols: string[] = [];
  const re = /\s*(?:"((?:[^"]|"")*)"|([^,]*))\s*(?:,|$)/y;
  while (re.lastIndex < line.length) {
    const m = re.exec(line);
    if (!m) break;
    cols.push((m[1] ?? m[2]).replace(/""/g, '"').trim());
  }
  return cols.filter(Boolean);
}
