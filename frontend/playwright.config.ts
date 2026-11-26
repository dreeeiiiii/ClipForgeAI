import { fileURLToPath } from "node:url";
import path from "node:path";
import { defineConfig } from "@playwright/test";

const frontend = fileURLToPath(new URL(".", import.meta.url));
const port = process.env.CLIPFORGE_TEST_PORT ?? "18765";
const baseURL = `http://127.0.0.1:${port}`;
const python = path.resolve(frontend, "../backend/venv/Scripts/python.exe");

export default defineConfig({
  testDir: "./e2e", workers: 1, fullyParallel: false, retries: 0,
  use: { baseURL, channel: "msedge", headless: true, viewport: { width: 1440, height: 1000 },
    launchOptions: { args: ["--disable-gpu"] }, screenshot: "only-on-failure", trace: "retain-on-failure" },
  webServer: {
    command: `"${python}" e2e/serve.py`, cwd: frontend,
    url: `${baseURL}/api/v1/health`, reuseExistingServer: false, timeout: 60_000,
    env: { CLIPFORGE_HOST: "127.0.0.1", CLIPFORGE_PORT: port,
      CLIPFORGE_DATA_DIR: path.resolve(frontend, "../data/verification/playwright") },
  },
});
