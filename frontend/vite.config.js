import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, /api and /uploads are proxied to the FastAPI backend,
// so the frontend can use relative URLs and no CORS setup is needed.
const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": BACKEND,
      "/uploads": BACKEND,
    },
  },
});
