import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
const allowedTunnelHost = process.env.QUICKMART_ALLOWED_HOST

export default defineConfig({
  plugins: [react()],
  server: {
    ...(allowedTunnelHost ? { allowedHosts: [allowedTunnelHost] } : {}),
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
})
