import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";

const frontendRoot = fileURLToPath(new URL("../", import.meta.url));
const backendRoot = fileURLToPath(new URL("../../backend/", import.meta.url));
const vite = fileURLToPath(new URL("../node_modules/vite/bin/vite.js", import.meta.url));

function launch(executable, args, cwd, env) {
  const child = spawn(executable, args, {
    cwd, env: { ...process.env, ...env }, stdio: ["pipe", "inherit", "inherit"], windowsHide: true,
  });
  const handle = { child, finished: false, error: null };
  handle.completion = new Promise((resolve) => {
    function finish(error) {
      handle.error = error;
      handle.finished = true;
      resolve();
    }
    child.once("error", finish);
    child.once("exit", (code, signal) => finish(new Error(`Child exited (${code ?? signal})`)));
  });
  child.stdin?.on("error", () => {});
  return handle;
}

async function endpointResponds(url) {
  try {
    return (await fetch(url, { signal: AbortSignal.timeout(1000) })).ok;
  } catch {
    return false;
  }
}

async function waitFor(url, handle) {
  const deadline = Date.now() + 90_000;
  while (Date.now() < deadline) {
    if (handle.finished) throw handle.error;
    if (await endpointResponds(url)) return;
    await delay(250);
  }
  throw new Error("Test server did not become ready at " + url);
}

export default async function startStack() {
  const serverPort = process.env.FLAME_BROWSER_PORT || "8011";
  const uiPort = process.env.FLAME_BROWSER_UI_PORT || "5179";
  const api = `http://127.0.0.1:${serverPort}`;
  const ui = `http://127.0.0.1:${uiPort}`;
  if (await endpointResponds(api + "/healthz") || await endpointResponds(ui)) {
    throw new Error("Browser test ports are in use. Set FLAME_BROWSER_PORT and FLAME_BROWSER_UI_PORT to unused ports.");
  }

  const backend = launch(process.env.PYTHON || "python", ["-m", "tests.browser_server"], backendRoot, {
    PYTHONDONTWRITEBYTECODE: "1", FLAME_BROWSER_PORT: serverPort,
    FLAME_BROWSER_ORIGIN: ui, FLAME_BROWSER_CLOSE_ON_STDIN: "1",
  });
  const frontend = launch(process.execPath, [vite, "--port", uiPort, "--strictPort"], frontendRoot, { VITE_API_URL: api });

  async function teardown() {
    if (!frontend.finished) frontend.child.kill();
    if (!backend.finished) {
      backend.child.stdin?.end();
      await Promise.race([backend.completion, delay(4000, undefined, { ref: false })]);
      if (!backend.finished) backend.child.kill();
    }
    await Promise.all([frontend.completion, backend.completion]);
  }

  try {
    await Promise.all([waitFor(api + "/healthz", backend), waitFor(ui, frontend)]);
  } catch (error) {
    await teardown();
    throw error;
  }
  return teardown;
}
