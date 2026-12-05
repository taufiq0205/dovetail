import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { Backend, seed } from "./backend";

// Not a spec file: `pnpm e2e` ignores it. Run it with `pnpm screenshots` (playwright.screenshots.config.ts).
const OUT = path.resolve(__dirname, "../../docs/images");
const backend = new Backend();

test.beforeAll(async () => {
  test.setTimeout(240_000);
  mkdirSync(OUT, { recursive: true });
  await backend.start();
  await seed();
});
test.afterAll(async () => {
  await backend.stop();
  backend.cleanup();
});

const shot = (page: Page, name: string) => page.screenshot({ path: path.join(OUT, `${name}.png`) });

// Presses the top-bar button `from` and waits until its label moves on to `to`.
async function step(page: Page, from: string, to: string) {
  await page.getByRole("button", { name: from, exact: true }).click();
  await expect(page.getByRole("button", { name: to, exact: true })).toBeVisible({ timeout: 120_000 });
}

test("captures the portfolio screenshots", async ({ page }) => {
  test.setTimeout(600_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByRole("status", { name: /Event stream/ })).toHaveAttribute("data-connection", "open");
  await expect(page.locator('[data-node-kind="Output"]')).toHaveCount(1);

  await page.getByRole("button", { name: "Hide", exact: true }).click();
  await shot(page, "canvas");

  await step(page, "Start: Baseline", "Next: Failure");
  await step(page, "Next: Failure", "Next: Fallback");
  await shot(page, "failure");

  await step(page, "Next: Fallback", "Next: Transplant");
  await step(page, "Next: Transplant", "Next: Reconstruction");
  await shot(page, "transplant");

  await step(page, "Next: Reconstruction", "Start again");
  await page.locator('[data-region="recovery"]').getByRole("heading", { name: "Recovery" }).waitFor();
  await shot(page, "recovery");
});
