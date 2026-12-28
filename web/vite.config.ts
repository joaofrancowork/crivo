import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  plugins: [react()],
  worker: { format: "es" },
  build: { target: "es2023" },
  // The worker reads the Python package from the folder above.
  server: {
    fs: { allow: [".."] },
    proxy: process.env.VITE_API_URL ? { "/v1": process.env.VITE_API_URL } : {},
  },
});
