import { defineConfig } from 'vite'
import { fileURLToPath } from 'node:url'
export default defineConfig({
  esbuild: { jsx: 'automatic' },
  build: { rollupOptions: { input: { studio: fileURLToPath(new URL('./index.html', import.meta.url)), reference: fileURLToPath(new URL('./api-reference.html', import.meta.url)) } } },
  server: { proxy: { '^/(extract|source|health|sample[.]pdf|docs|swagger|redoc|openapi[.]json)': 'http://127.0.0.1:3000' } },
})
