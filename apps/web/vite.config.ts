import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const apiPaths = [
  "/health",
  "/ready",
  "/metrics",
  "/api",
  "/docs",
  "/openapi.json",
  "/auth",
  "/triage",
  "/doctors",
  "/departments",
  "/patients",
  "/staff",
  "/appointments",
  "/resources",
  "/notifications",
  "/audit-logs",
  "/analytics",
  "/agents",
];

const apiTarget = process.env.VITE_PROXY_TARGET ?? "http://localhost:8000";
const wsTarget = apiTarget.replace(/^http/, "ws");

const proxy: Record<string, string | { target: string; ws: boolean }> = {};
for (const p of apiPaths) {
  proxy[p] = apiTarget;
}
proxy["/ws"] = { target: wsTarget, ws: true };

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy,
  },
});
