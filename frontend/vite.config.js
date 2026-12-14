import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development the backend runs separately (uvicorn on :8000); proxy /api to it
// so the app uses the same relative URLs as in production behind nginx.
const api = {
  '/api': {
    target: process.env.API_TARGET ?? 'http://localhost:8000',
    rewrite: path => path.replace(/^\/api/, ''),
  },
}

export default defineConfig({
  plugins: [react()],
  server: { proxy: api },
  preview: { proxy: api },
})
