import { defineConfig } from "@playwright/test";

const executablePath = process.env.PLAYWRIGHT_EXECUTABLE_PATH;
const uiPort = process.env.FLAME_BROWSER_UI_PORT || "5179";
const frontend = `http://127.0.0.1:${uiPort}`;

export default defineConfig({
  testDir: "./tests",
  globalSetup: "./tests/start-stack.mjs",
  workers: 1,
  timeout: 90_000,
  use: {
    baseURL: frontend,
    launchOptions: executablePath ? { executablePath } : {},
    trace: "retain-on-failure",
  },
});
