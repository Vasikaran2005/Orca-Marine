import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  // Read ORCA_PORT from .env so the dev proxy always matches the Flask
  // server's actual port instead of a hardcoded value that can drift.
  const env = loadEnv(mode, process.cwd(), '');
  const backendUrl = `http://127.0.0.1:${env.ORCA_PORT || '5000'}`;

  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/api': backendUrl,
        '/socket.io': {
          target: backendUrl,
          ws: true,
        },
      },
    },
  };
});
