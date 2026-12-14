import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const { TELEMETRY_API_KEY } = loadEnv(mode, process.cwd(), 'TELEMETRY_API_KEY')

  return {
    plugins: [react()],
    server: {
      port: 3000,
      host: 'localhost',
      proxy: {
        '^/api/telemetry/event(?:\\?|$)': {
          target: 'http://127.0.0.1:8000',
          headers: { 'X-API-Key': TELEMETRY_API_KEY || '' },
        },
      },
    },
  }
})
