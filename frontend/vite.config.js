// =============================================================================
// 文件: vite.config.js
// 描述: Vite 构建工具配置
// 说明: 配置开发服务器代理，将 /api 请求转发至后端 FastAPI 服务
// =============================================================================
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],

  // 开发服务器配置
  server: {
    host: '0.0.0.0',
    port: 5173,
    allowedHosts: true,
    // 代理配置：将前端 /api 请求转发到后端 FastAPI
    // 这样前端无需写完整的后端地址，也能避免跨域问题
    proxy: {
      '/api': {
        target: 'http://localhost:8000',  // FastAPI 后端地址
        changeOrigin: true,
      }
    }
  }
})
