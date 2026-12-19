
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['veyra-icon.png'],
      manifest: {
        name: 'VEYRA - Connected Healthcare',
        short_name: 'VEYRA',
        description: 'Your health records, intelligently connected.',
        theme_color: '#102A43',
        background_color: '#F4F8FF',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        icons: [
  {
    src: '/veyra-icon.png',
    sizes: 'any',
    type: 'image/png',
    purpose: 'any'
  }
]
      }
    })
  ],
})
