import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'
import { fileURLToPath } from 'url'

const __dirname = fileURLToPath(new URL('.', import.meta.url))
const UTF8_CONTENT_TYPES = [
  'text/html',
  'text/css',
  'text/javascript',
  'application/javascript',
  'application/json',
]

function withUtf8Charset(contentType) {
  if (typeof contentType !== 'string') {
    return contentType
  }

  const normalized = contentType.toLowerCase()
  if (normalized.includes('charset=')) {
    return contentType
  }

  if (UTF8_CONTENT_TYPES.some((prefix) => normalized.startsWith(prefix))) {
    return `${contentType}; charset=utf-8`
  }

  return contentType
}

function utf8CharsetPlugin() {
  return {
    name: 'utf8-charset-plugin',
    configureServer(server) {
      server.middlewares.use((_req, res, next) => {
        const originalSetHeader = res.setHeader.bind(res)

        res.setHeader = (name, value) => {
          if (String(name).toLowerCase() === 'content-type' && typeof value === 'string') {
            return originalSetHeader(name, withUtf8Charset(value))
          }

          return originalSetHeader(name, value)
        }

        next()
      })
    },
  }
}

export default defineConfig({
  plugins: [vue(), utf8CharsetPlugin()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
      // 将 vis-network 指向独立 ESM 构建，避免 Rolldown 解析 peer 依赖时出错
      'vis-network': resolve(__dirname, 'node_modules/vis-network/standalone/esm/vis-network.js'),
      'vis-data': resolve(__dirname, 'node_modules/vis-data/peer/esm/vis-data.js'),
    }
  },
  optimizeDeps: {
    include: ['vis-network', 'vis-data']
  },
  server: {
    host: '0.0.0.0',
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        // SSE 流式响应配置
        configure: (proxy) => {
          proxy.on('proxyRes', (proxyRes) => {
            // 确保流式响应不被缓冲
            if (proxyRes.headers['transfer-encoding'] === 'chunked') {
              proxyRes.headers['X-Accel-Buffering'] = 'no'
            }
          })
        }
      }
    }
  }
})
