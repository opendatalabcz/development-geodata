import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    // the backend runs separately (uvicorn on port 8000); the browser only talks to Vite
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
