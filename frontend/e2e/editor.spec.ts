import { expect, test, type Page } from "@playwright/test";
import { api, Backend, seed, type Seed } from "./backend";

// One backend for the whole file; the last test restarts it, so the tests run in order.
test.describe.configure({ mode: "serial" });

const backend = new Backend();
let ids: Seed;

test.beforeAll(async () => {
  test.setTimeout(240_000);
  await backend.start();
  ids = await seed();
});
test.afterAll(async () => {
  await backend.stop();
  backend.cleanup();
});

const connection = (page: Page) => page.getByRole("status", { name: /Event stream/ });
// The revision id is the mono span in the Identity_Pill, next to the "Dovetail" label.
const activeRevision = (page: Page) => page.getByText("Dovetail", { exact: true }).locator("xpath=..").locator(".font-mono");

// Node kinds live in the Library_Popover, opened from the "Add node" toolbar button.
const openLibrary = (page: Page) => page.getByRole("button", { name: "Add node" }).click();

async function submitGraph(page: Page) {
  await page.getByRole("button", { name: /^Actions/ }).click();
  await page.getByRole("option", { name: "Submit graph" }).click();
}

async function openLive(page: Page) {
  await page.goto("/");
  await expect(connection(page)).toHaveAttribute("data-connection", "open");
  await expect(page.locator('[data-node-kind="Output"]')).toHaveCount(1);
}

test("drags a node from the library onto the canvas (R17.1)", async ({ page }) => {
  await openLive(page);
  await openLibrary(page);
  // x is past the popover (left-16, w-72) so the drop lands on the pane.
  await page.getByLabel("Node type Data source").dragTo(page.locator(".react-flow__pane"), {
    targetPosition: { x: 500, y: 300 },
  });
  await expect(page.locator('[data-node-kind="Data_Source"]')).toHaveCount(2);
});

test("an invalid graph is rejected and the offending node is highlighted (R17.4)", async ({ page }) => {
  await openLive(page);
  // A dropped Output has an unconnected input, which the Graph_Validator rejects.
  await openLibrary(page);
  await page.getByLabel("Node type Output").dragTo(page.locator(".react-flow__pane"), {
    targetPosition: { x: 500, y: 300 },
  });
  await expect(page.locator('[data-node-kind="Output"]')).toHaveCount(2);
  await submitGraph(page);
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.locator('.react-flow__node[data-id="output"]')).toHaveClass(/outline-2/);
  await expect(page.locator('.react-flow__node[data-id="out"]')).not.toHaveClass(/outline-2/);
});

test("a node state change shows on the canvas within 1 s of the RunEvent (R16.3)", async ({ page }) => {
  await openLive(page);
  const failing = ids.organs[0];
  const badge = page.locator(`.react-flow__node[data-id="${failing}"] [data-state]`);
  await expect(badge).toHaveAttribute("data-state", "Idle");
  await api("POST", "/failures/disable-node", { node_id: failing });
  await api("POST", "/runs", { split: "test" });
  await expect(badge).toHaveAttribute("data-state", "Failed", { timeout: 1000 });
  await api("POST", "/failures/restore", { node_id: failing });
});

test("an event naming another revision swaps the canvas to it (R16.4)", async ({ page }) => {
  await openLive(page);
  await expect(activeRevision(page)).toHaveText(ids.full);
  await expect(page.locator('[data-node-kind="Combiner"]')).toHaveCount(1);
  await api("POST", `/graph/${ids.single}/activate`);
  await expect(activeRevision(page)).toHaveText(ids.single);
  await expect(page.locator('[data-node-kind="Combiner"]')).toHaveCount(0);
  await expect(page.locator('[data-node-kind="Organ_Node"]')).toHaveCount(1);
  await api("POST", `/graph/${ids.full}/activate`);
});

test("shows a disconnect indicator and re-syncs after the backend restarts (R16.5, R17.5)", async ({ page }) => {
  test.setTimeout(120_000);
  await openLive(page);
  await backend.stop();
  await expect(connection(page)).toHaveAttribute("data-connection", "closed");
  await expect(connection(page)).toContainText("Disconnected");
  // The restarted backend forgot its Active_Revision; the client must read the new one on reconnect.
  await backend.start();
  ids = await seed();
  await api("POST", `/graph/${ids.single}/activate`);
  await expect(connection(page)).toHaveAttribute("data-connection", "open", { timeout: 30_000 });
  await expect(activeRevision(page)).toHaveText(ids.single);
  await expect(page.locator('[data-node-kind="Combiner"]')).toHaveCount(0);
});
