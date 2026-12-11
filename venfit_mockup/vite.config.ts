import { existsSync } from 'node:fs'
import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

if (existsSync('.env')) process.loadEnvFile('.env')

// 개발 서버에서 /api를 같이 띄운다 (배포는 server/index.ts)
const api = (): Plugin => ({
  name: 'venfit-api',
  configureServer(server) {
    server.middlewares.use(async (req, res, next) => {
      if (!req.url?.startsWith('/api/')) return next()
      const { handleApi } = await server.ssrLoadModule('/server/api.ts')
      await handleApi(req, res)
    })
  },
})

export default defineConfig({
  plugins: [react(), api()],
  server: { port: 5180 },
})
