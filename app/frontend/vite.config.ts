import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    // the browser only talks to Vite, which forwards /api to the backend ($API_URL in Docker)
    proxy: { "/api": process.env.API_URL ?? "http://127.0.0.1:8000" },
  },
});
