import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // During development, send any /api request to the Python API on port 8000.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
