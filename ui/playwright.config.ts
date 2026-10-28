import path from "node:path";

import { defineConfig } from "@playwright/test";

const PORT = 8765;
// مجلد بيانات معزول حتى لا تلمس الاختبارات إعدادات المستخدم الحقيقية
const isolatedAppData = path.resolve("test-results", "appdata");

export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    channel: "msedge",
    viewport: { width: 1280, height: 800 },
  },
  expect: { toHaveScreenshot: { maxDiffPixelRatio: 0.02 } },
  webServer: {
    command: `uv run --project .. python -m llmperf --headless --port ${PORT}`,
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: { LLMPERF_FAKE: "1", LLMPERF_TOKEN: "e2e-token", LOCALAPPDATA: isolatedAppData },
  },
});
