import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from "node:url";


// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    },
  },
  define:{
    global: 'globalThis'
  },
  server: {
    proxy: {
      "/api": {
        target: "http://localhost:8080",
        rewrite: (path) => path.replace(/^\/api/, ''),
        changeOrigin: true,
      },
      "/fast": {
        target: 'http://localhost:8000',
        rewrite: (path) => path.replace(/^\/fast/, ''),
        ws: true,
        changeOrigin: true,
      },
    }
  }
})
