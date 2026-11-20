import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: the API runs on :8600 (uvicorn washeej.api.server:app --port 8600). Build: FastAPI serves web/dist.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': { target: 'http://127.0.0.1:8600', changeOrigin: true } } },
  build: { outDir: 'dist', chunkSizeWarningLimit: 1600 },
})
