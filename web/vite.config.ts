import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Override the API port when another service uses 8000.
    proxy: {
      '/api': 'http://127.0.0.1:' + (process.env.FAREWAY_API_PORT || '8000'),
    },
  },
})
