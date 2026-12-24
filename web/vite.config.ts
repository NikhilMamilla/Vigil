import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // The API allows this exact origin, so fail rather than move to another port.
  // The dashboard reads the reason sentences from contracts/, one folder up.
  server: { port: 5173, strictPort: true, fs: { allow: ['..'] } },
  test: { environment: 'jsdom', setupFiles: './src/test-setup.ts' },
})
