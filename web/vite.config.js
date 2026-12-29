import { defineConfig } from 'vite'
export default defineConfig({
  esbuild: { jsx: 'automatic' },
  server: { proxy: { '^/(extract|health|sample[.]pdf|docs|openapi[.]json)': 'http://127.0.0.1:3000' } },
})
