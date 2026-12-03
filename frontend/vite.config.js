import { defineConfig, loadEnv } from "vite";

const proxy = {
  "/api": {
    target: "http://127.0.0.1:8000",
    rewrite: (path) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig(({ command, mode }) => {
  const api = (process.env.VITE_API_URL || loadEnv(mode, process.cwd(), "VITE_").VITE_API_URL || "").trim();
  if (command === "build" && process.env.VERCEL === "1") {
    const url = URL.canParse(api) ? new URL(api) : null;
    if (!url || url.protocol !== "https:" || url.pathname !== "/" || url.username || url.password || url.search || url.hash) {
      throw new Error("Set VITE_API_URL to the HTTPS Render origin before building on Vercel.");
    }
  }
  return {
    server: { host: "127.0.0.1", proxy },
    preview: { host: "127.0.0.1", proxy },
  };
});
