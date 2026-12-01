import { defineConfig } from "@playwright/test";
// Own ports so the tests never touch a dev backend (8000) or dev frontend (3000).
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { baseURL: "http://127.0.0.1:3100", viewport: { width: 1440, height: 900 } },
  webServer: {
    command: "pnpm dev --hostname 127.0.0.1 --port 3100",
    url: "http://127.0.0.1:3100",
    reuseExistingServer: true,
    env: { NEXT_PUBLIC_API_URL: "http://127.0.0.1:8765" },
  },
});
