import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// Separate from `pnpm e2e`: only e2e/screenshots.ts runs here.
export default defineConfig({
  ...base,
  testMatch: /e2e\/screenshots\.ts$/,
});
