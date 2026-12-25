
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['veyra-icon.png'],
      workbox: {
        // Never cache authenticated API responses or private medical records
        navigateFallbackDenylist: [/^\/api\//],
        runtimeCaching: [
          {
            urlPattern: /^\/api\/.*/i,
            handler: 'NetworkOnly',
          },
        ],
      },
      manifest: {
        name: 'VEYRA - Connected Healthcare',
        short_name: 'VEYRA',
        description: 'Your health records, intelligently connected.',
        theme_color: '#07152E',
        background_color: '#F4F8FF',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        icons: [
          {
            src: '/veyra-icon.png',
            sizes: 'any',
            type: 'image/png',
            purpose: 'any',
          },
        ],
      },
    }),
  ],

  preview: {
    allowedHosts: ['veyra-4.onrender.com'],
  },
});
