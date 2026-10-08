import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Local backend (campfinder-web/backend, `npm run dev`). Netlify routes /api in production.
  server: { proxy: { "/api": "http://localhost:8787" } },
});
