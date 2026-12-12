import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The UI calls /api on its own origin; Vite forwards it to the backend.
// This makes the same build work on localhost and through Tailscale Serve
// (https://<mac>.<tailnet>.ts.net:8443) with no CORS or URL changes.
const apiProxy = {
  '/api': {
    target: 'http://127.0.0.1:8012',
    ws: true, // live dictation streams over a WebSocket
    rewrite: (path: string) => path.replace(/^\/api/, ''),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5180, strictPort: true, allowedHosts: ['.ts.net'], proxy: apiProxy },
  preview: { port: 5180, strictPort: true, allowedHosts: ['.ts.net'], proxy: apiProxy },
});
