// =============================================================================
// 文件: src/main.js
// 描述: Vue3 应用入口文件
// =============================================================================
import { createApp } from 'vue'
import App from './App.vue'
import './style.css'  // 引入全局 Tailwind CSS 样式

// 创建并挂载 Vue 应用
const app = createApp(App)
app.mount('#app')
