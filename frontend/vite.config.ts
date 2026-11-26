import { fileURLToPath } from "node:url";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, fileURLToPath(new URL("..", import.meta.url)), "CLIPFORGE_");
  const port = Number(process.env.CLIPFORGE_PORT ?? env.CLIPFORGE_PORT ?? 8000);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error("CLIPFORGE_PORT must be a valid port");
  const target = `http://127.0.0.1:${port}`;
  return {
    plugins: [react()],
    server: { host: "127.0.0.1", proxy: { "/api": {
      target, changeOrigin: true,
      configure(proxy) {
        proxy.on("proxyReq", (proxyRequest, request) => {
          const origin = request.headers.origin;
          if (!origin) return;
          try {
            const parsed = new URL(origin);
            if (["127.0.0.1", "localhost"].includes(parsed.hostname) && parsed.origin === `http://${request.headers.host}`) {
              proxyRequest.setHeader("Origin", target);
            }
          } catch { /* Invalid origins pass through for the API to reject. */ }
        });
      },
    } } },
    test: { environment: "node", include: ["src/**/*.test.{ts,tsx}"] },
  };
});
