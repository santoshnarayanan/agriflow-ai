import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, the UI calls the FastAPI backend through these proxied paths,
// so the browser never needs to know the backend address.
const BACKEND = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/chat": BACKEND,
      "/farms": BACKEND,
      "/fields": BACKEND,
      "/agent": BACKEND,
      "/diagnoses": BACKEND,
      "/soil-reports": BACKEND,
    },
  },
});
