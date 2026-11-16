import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Docker-Setup: Browser geht über den TLS-Proxy (https://localhost:8443, siehe
// proxy/haproxy.cfg), API-Pfade sind dann relativ. Wird der Vite-Port direkt
// aufgerufen, leitet der Dev-Server dieselben Flask-Pfade an VITE_DEV_API_PROXY
// weiter (gleiche Regeln wie im HAProxy - /tools/resume und /resumes ohne
// weiteres Segment sind React-Seiten).
const apiTarget = process.env.VITE_DEV_API_PROXY
const hmrClientPort = process.env.VITE_HMR_CLIENT_PORT

const flaskPaths = [
  '^/api/',
  '^/static/',
  '^/flasgger_static/',
  '^/apidocs',
  '^/(favicon\.ico|apispec\.json)$',
  '^/jobs/extract-upload$',
  '^/tools/(resume|joboffer)/.+',
  '^/resumes/[0-9]+/file$',
]

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    // Host-Header kommt hinter dem Proxy als "localhost:8443".
    allowedHosts: true,
    hmr: hmrClientPort ? { clientPort: Number(hmrClientPort) } : undefined,
    proxy: apiTarget
      ? Object.fromEntries(flaskPaths.map((path) => [path, { target: apiTarget }]))
      : undefined,
    // Läuft im Docker-Container gegen einen Windows-Bind-Mount (./frontend) - inotify
    // erkennt dort Änderungen vom Host oft nicht zuverlässig, daher Polling statt
    // Dateisystem-Events für den Watcher.
    watch: {
      usePolling: true,
      interval: 300,
    },
  },
})
