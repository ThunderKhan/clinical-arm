import { defineConfig } from 'vite'
export default defineConfig({
  server: { proxy: { '^/(extract|health|sample[.]pdf|docs|openapi[.]json)': 'http://127.0.0.1:8000' } },
})
