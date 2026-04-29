<script setup>
import { ref, computed, onMounted } from 'vue'
import DetectPanel from './components/DetectPanel.vue'
import ChatPanel from './components/ChatPanel.vue'
import { login, register, createWeappBridgeTicket, createWeappCode } from './api/index.js'

const statusCards = [
  { title: '检测引擎', value: 'YOLOv11 分类模型', tag: '在线', tone: 'emerald' },
  { title: '知识检索', value: 'RAG + ChromaDB', tag: '已接入', tone: 'blue' },
  { title: '疾病知识', value: '6 大类 / 88 种疾病', tag: '结构化', tone: 'violet' },
  { title: '系统版本', value: 'SheepExpr-AI v1.2.0', tag: '增强版', tone: 'amber' },
]

const currentUser = ref(null)
const authReady = ref(false)
const authMode = ref('login')
const authLoading = ref(false)
const authError = ref('')
const authForm = ref({ username: '', password: '', confirmPassword: '', rememberMe: true })
const activeTab = ref('detect')  // 'detect' | 'chat'

const isLogin = computed(() => authMode.value === 'login')
const isLoggedIn = computed(() => !!currentUser.value)

const LOGIN_STORE_KEY = 'sheep_auth'
const DEFAULT_EXPIRE_HOURS = 24

const weappTicketLoading = ref(false)
const weappQrImageUrl = ref('')
const weappError = ref('')


async function refreshWeappTicket() {
  if (!currentUser.value?.username || weappTicketLoading.value) return
  weappTicketLoading.value = true
  weappError.value = ''
  try {
    const res = await createWeappBridgeTicket(currentUser.value.username)
    if (!res.ticket) {
      weappQrImageUrl.value = ''
      return
    }

    const codeRes = await createWeappCode(res.ticket)
    weappQrImageUrl.value = codeRes.image_data_url || codeRes.weapp_code_url || ''
  } catch (err) {
    weappError.value = err.message || '二维码生成失败'
  } finally {
    weappTicketLoading.value = false
  }
}

onMounted(async () => {
  const raw = localStorage.getItem(LOGIN_STORE_KEY)
  if (raw) {
    try {
      const parsed = JSON.parse(raw)
      if (parsed?.user && parsed?.expireAt && Date.now() < parsed.expireAt) {
        currentUser.value = parsed.user
      } else {
        localStorage.removeItem(LOGIN_STORE_KEY)
      }
    } catch {
      localStorage.removeItem(LOGIN_STORE_KEY)
    }
  }

  if (currentUser.value?.username) {
    await refreshWeappTicket()
  }

  authReady.value = true
})



function switchMode(mode) {
  authMode.value = mode
  authError.value = ''
  authForm.value = { username: '', password: '', confirmPassword: '', rememberMe: true }
}

function logout() {
  currentUser.value = null
  weappQrImageUrl.value = ''
  weappError.value = ''
  localStorage.removeItem(LOGIN_STORE_KEY)
}

function saveLogin(user, rememberMe) {
  const ms = rememberMe ? DEFAULT_EXPIRE_HOURS * 60 * 60 * 1000 : 30 * 60 * 1000
  localStorage.setItem(LOGIN_STORE_KEY, JSON.stringify({ user, expireAt: Date.now() + ms }))
}

async function submitAuth() {
  const username = authForm.value.username.trim()
  const password = authForm.value.password.trim()
  if (username.length < 3) { authError.value = '用户名至少 3 位'; return }
  if (password.length < 6) { authError.value = '密码至少 6 位'; return }
  if (!isLogin.value && authForm.value.confirmPassword.trim() !== password) {
    authError.value = '两次密码输入不一致'; return
  }
  authLoading.value = true
  authError.value = ''
  try {
    const res = isLogin.value ? await login(username, password) : await register(username, password)
    currentUser.value = res.user
    saveLogin(res.user, authForm.value.rememberMe)
    await refreshWeappTicket()
  } catch (err) {
    authError.value = err.message
  } finally {
    authLoading.value = false
  }
}
</script>

<template>
  <div v-if="!authReady" class="min-h-screen bg-[#070b16]"></div>

  <!-- ===== 登录 / 注册页 ===== -->
  <div v-else-if="!isLoggedIn" class="min-h-screen relative overflow-hidden flex items-center justify-center app-shell">
    <div class="pointer-events-none absolute inset-0">
      <div class="absolute -top-32 -left-32 h-96 w-96 rounded-full blur-3xl bg-emerald-500/20"></div>
      <div class="absolute top-1/2 -right-32 h-96 w-96 rounded-full blur-3xl bg-blue-500/20"></div>
      <div class="absolute bottom-0 left-1/3 h-72 w-72 rounded-full blur-3xl bg-violet-500/15"></div>
      <div class="grid-overlay absolute inset-0"></div>
    </div>
    <div class="relative z-10 w-full max-w-md px-4">
      <div class="text-center mb-8">
        <div class="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-br from-emerald-400 via-green-500 to-cyan-500 shadow-xl shadow-emerald-500/30 text-white text-2xl font-bold mb-4">羊</div>
        <h1 class="text-2xl font-semibold text-white">羊面部表情异常检测系统</h1>
        <p class="text-sm text-slate-400 mt-1">SheepExpr-AI · 智能问诊与检测平台</p>
      </div>
      <div class="rounded-2xl border border-slate-700/80 bg-slate-900/80 backdrop-blur-xl shadow-2xl shadow-black/40 p-6">
        <div class="flex mb-5 rounded-xl overflow-hidden border border-slate-700/60">
          <button @click="switchMode('login')" class="flex-1 py-2.5 text-sm font-medium transition-all" :class="isLogin ? 'bg-blue-600 text-white' : 'text-slate-400 hover:bg-slate-800'">登录</button>
          <button @click="switchMode('register')" class="flex-1 py-2.5 text-sm font-medium transition-all" :class="!isLogin ? 'bg-blue-600 text-white' : 'text-slate-400 hover:bg-slate-800'">注册</button>
        </div>
        <div class="space-y-3">
          <div><label class="block text-xs text-slate-400 mb-1">用户名</label>
            <input v-model="authForm.username" type="text" placeholder="至少 3 位" @keydown.enter="submitAuth" class="w-full px-3 py-2.5 rounded-lg bg-slate-800 border border-slate-700 text-slate-100 outline-none focus:border-blue-500 transition" />
          </div>
          <div><label class="block text-xs text-slate-400 mb-1">密码</label>
            <input v-model="authForm.password" type="password" placeholder="至少 6 位" @keydown.enter="submitAuth" class="w-full px-3 py-2.5 rounded-lg bg-slate-800 border border-slate-700 text-slate-100 outline-none focus:border-blue-500 transition" />
          </div>
          <div v-if="!isLogin"><label class="block text-xs text-slate-400 mb-1">确认密码</label>
            <input v-model="authForm.confirmPassword" type="password" placeholder="再次输入密码" @keydown.enter="submitAuth" class="w-full px-3 py-2.5 rounded-lg bg-slate-800 border border-slate-700 text-slate-100 outline-none focus:border-blue-500 transition" />
          </div>
          <label class="flex items-center gap-2 text-xs text-slate-300 select-none">
            <input v-model="authForm.rememberMe" type="checkbox" class="accent-blue-500" /> 记住我（勾选 24h，不勾选 30min）
          </label>
          <p v-if="authError" class="text-sm text-red-400 bg-red-400/10 border border-red-400/20 rounded-lg px-3 py-2">{{ authError }}</p>
          <button @click="submitAuth" :disabled="authLoading"
            class="w-full py-2.5 mt-1 rounded-xl font-medium text-sm transition-all"
            :class="authLoading ? 'bg-slate-700 text-slate-400 cursor-not-allowed' : 'bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-500 hover:to-cyan-500 text-white shadow-lg shadow-blue-500/20'">
            <span v-if="authLoading" class="flex items-center justify-center gap-2">
              <svg class="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>处理中...
            </span>
            <span v-else>{{ isLogin ? '进入系统' : '注册并进入' }}</span>
          </button>
        </div>
      </div>
      <p class="text-center text-xs text-slate-500 mt-5">* AI 建议仅供参考，不作为实际诊断依据</p>
    </div>
  </div>

  <!-- ===== 主功能页（已登录） ===== -->
  <div v-else class="min-h-screen text-slate-100 relative overflow-hidden app-shell">
    <div class="pointer-events-none absolute inset-0">
      <div class="absolute -top-24 -left-24 h-80 w-80 rounded-full blur-3xl bg-emerald-500/15"></div>
      <div class="absolute top-1/3 -right-24 h-96 w-96 rounded-full blur-3xl bg-blue-500/15"></div>
      <div class="absolute bottom-0 left-1/3 h-72 w-72 rounded-full blur-3xl bg-violet-500/10"></div>
      <div class="grid-overlay absolute inset-0"></div>
    </div>

    <header class="sticky top-0 z-30 border-b border-slate-800/80 bg-[#090f1f]/85 backdrop-blur-xl">
      <div class="max-w-7xl mx-auto px-6 h-16 flex items-center gap-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-400 via-green-500 to-cyan-500 shadow-lg shadow-emerald-500/20 flex items-center justify-center text-white font-bold">羊</div>
          <div>
            <p class="text-sm text-slate-300 tracking-wide">SheepExpr-AI Intelligent Platform</p>
            <h1 class="text-base md:text-lg font-semibold text-white">羊面部表情异常检测与智能问诊系统</h1>
          </div>
        </div>

        <div class="ml-auto flex items-center gap-2.5">
          <span class="px-2.5 py-1 rounded-full text-xs font-medium border border-emerald-400/30 text-emerald-300 bg-emerald-400/10">模型接口已预留</span>
          <span class="px-2.5 py-1 rounded-full text-xs font-medium border border-amber-400/30 text-amber-300 bg-amber-400/10">Demo 模式</span>
          <span class="px-2.5 py-1 rounded-full text-xs font-medium border border-blue-400/30 text-blue-300 bg-blue-400/10">{{ currentUser.username }}</span>
          <button @click="logout" class="px-3 py-1.5 text-xs rounded-lg border border-slate-600 text-slate-300 hover:bg-slate-700/60">退出登录</button>
        </div>
      </div>
    </header>

    <main class="relative z-10 max-w-7xl mx-auto w-full px-6 py-6 md:py-8 space-y-6">
      <section class="rounded-2xl border border-slate-700/60 bg-slate-900/60 backdrop-blur-md p-5 md:p-6 shadow-2xl shadow-black/30">
        <div class="flex flex-col md:flex-row md:items-end gap-4 md:gap-8">
          <div class="flex-1">
            <p class="text-xs uppercase tracking-[0.3em] text-cyan-300/80 mb-2">Livestock AI Diagnostics Console</p>
            <h2 class="text-2xl md:text-3xl font-semibold leading-tight text-white">
              面向养殖场景的
              <span class="text-transparent bg-clip-text bg-gradient-to-r from-emerald-300 to-cyan-300">多模块临床辅助系统</span>
            </h2>
            <p class="mt-3 text-sm text-slate-300 max-w-3xl leading-7">
              保留原有两大核心能力：左侧进行羊面部图像异常检测，右侧进行专家问诊式知识推理。
              现已支持登录注册、历史会话、会话重命名删除与回答流式输出。
            </p>
          </div>

          <div class="min-w-[240px] rounded-xl border border-cyan-400/20 bg-cyan-500/5 px-4 py-3">
            <p class="text-xs text-cyan-200/90 mb-1">当前工作流</p>
            <p class="text-sm text-slate-100 font-medium">登录账号 → 上传图像/实时识别 → 模型推理 → 历史问诊追踪</p>
            <p class="text-xs text-slate-400 mt-2">适用于教学展示、答辩演示与系统原型验证</p>
          </div>
        </div>
      </section>

      <section class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <article v-for="item in statusCards" :key="item.title" class="rounded-xl border border-slate-700/60 bg-slate-900/55 px-4 py-4 backdrop-blur-md hover:border-slate-500/80 transition-all duration-300">
          <div class="flex items-center justify-between mb-2">
            <p class="text-xs text-slate-400">{{ item.title }}</p>
            <span class="text-[11px] px-2 py-0.5 rounded-full border" :class="{
              'text-emerald-300 border-emerald-400/30 bg-emerald-400/10': item.tone === 'emerald',
              'text-blue-300 border-blue-400/30 bg-blue-400/10': item.tone === 'blue',
              'text-violet-300 border-violet-400/30 bg-violet-400/10': item.tone === 'violet',
              'text-amber-300 border-amber-400/30 bg-amber-400/10': item.tone === 'amber'
            }">{{ item.tag }}</span>
          </div>
          <p class="text-sm font-medium text-slate-100">{{ item.value }}</p>
        </article>
      </section>

      <section class="rounded-2xl border border-cyan-500/20 bg-slate-900/65 p-5 shadow-xl shadow-cyan-900/20 backdrop-blur-md">
        <div class="flex items-center justify-between gap-4 mb-4">
          <div>
            <p class="text-[11px] tracking-[0.22em] uppercase text-cyan-300/80">WeChat Mini Program</p>
            <p class="text-base font-semibold text-white mt-1">扫码进入小程序</p>
          </div>
          <button
            @click="refreshWeappTicket"
            :disabled="weappTicketLoading"
            class="text-xs px-3 py-1.5 rounded-md border transition-all"
            :class="weappTicketLoading
              ? 'border-slate-700 text-slate-500 cursor-not-allowed'
              : 'border-cyan-400/30 text-cyan-300 bg-cyan-500/10 hover:bg-cyan-500/20'"
          >
            {{ weappTicketLoading ? '生成中...' : '刷新二维码' }}
          </button>
        </div>

        <div class="w-[220px] h-[220px] rounded-xl border border-slate-700 bg-slate-800/70 p-2 flex items-center justify-center mx-auto">
          <img
            v-if="weappQrImageUrl"
            :src="weappQrImageUrl"
            alt="小程序二维码"
            class="w-full h-full rounded-lg object-contain bg-white"
          />
          <p v-else class="text-xs text-slate-500 text-center px-3">点击“刷新二维码”后显示</p>
        </div>
        <p v-if="weappError" class="mt-3 text-xs text-red-400 text-center">{{ weappError }}</p>
      </section>


      <!-- Tab 切换栏 -->
      <section class="flex gap-2">
        <button
          @click="activeTab = 'detect'"
          class="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-medium border transition-all duration-200"
          :class="activeTab === 'detect'
            ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-300'
            : 'border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-200'"
        >
          <span class="w-2 h-2 rounded-full" :class="activeTab === 'detect' ? 'bg-emerald-400' : 'bg-slate-600'"></span>
          图像检测
        </button>
        <button
          @click="activeTab = 'chat'"
          class="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-medium border transition-all duration-200"
          :class="activeTab === 'chat'
            ? 'bg-blue-500/15 border-blue-400/40 text-blue-300'
            : 'border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-200'"
        >
          <span class="w-2 h-2 rounded-full" :class="activeTab === 'chat' ? 'bg-blue-400' : 'bg-slate-600'"></span>
          专家问诊
        </button>
      </section>

      <!-- 检测面板（全宽） -->
      <section v-show="activeTab === 'detect'" class="relative rounded-2xl border border-emerald-500/20 bg-slate-900/65 p-6 shadow-xl shadow-emerald-900/20 backdrop-blur-md flex flex-col overflow-hidden" style="min-height:70vh">
        <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-emerald-400/80 to-transparent"></div>
        <div class="mb-5 flex items-center justify-between">
          <div>
            <p class="text-[11px] tracking-[0.22em] uppercase text-emerald-300/80">Vision Module</p>
            <p class="text-lg font-semibold text-white mt-0.5">羊面部表情图像异常识别</p>
            <p class="text-xs text-slate-400 mt-1">上传羊面部图片，YOLOv11 实时分类检测</p>
          </div>
          <span class="text-xs px-2 py-1 rounded-md border border-emerald-400/25 text-emerald-300 bg-emerald-500/10">/api/detect</span>
        </div>
        <DetectPanel />
      </section>

      <!-- 问诊面板（全宽，有固定高度支撑聊天区滚动） -->
      <section v-show="activeTab === 'chat'" class="relative rounded-2xl border border-blue-500/20 bg-slate-900/65 shadow-xl shadow-blue-900/20 backdrop-blur-md overflow-hidden flex flex-col" style="height:80vh">
        <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-blue-400/80 to-transparent"></div>
        <div class="px-6 pt-5 pb-3 flex items-center justify-between flex-shrink-0">
          <div>
            <p class="text-[11px] tracking-[0.22em] uppercase text-blue-300/80">Language Module</p>
            <p class="text-lg font-semibold text-white mt-0.5">RAG 知识检索与专家问诊</p>
            <p class="text-xs text-slate-400 mt-1">基于《简明羊病诊断与防治》知识库，结合 DeepSeek 生成建议</p>
          </div>
          <span class="text-xs px-2 py-1 rounded-md border border-blue-400/25 text-blue-300 bg-blue-500/10">/api/chat</span>
        </div>
        <div class="flex-1 min-h-0 px-6 pb-5">
          <ChatPanel :username="currentUser?.username || ''" />
        </div>
      </section>
    </main>

    <footer class="relative z-10 border-t border-slate-800/80 py-3 bg-[#090f1f]/70 backdrop-blur-sm">
      <p class="text-center text-xs text-slate-500">SheepExpr-AI · 基于深度学习与 RAG 的羊病辅助诊断系统 · 当前为演示环境</p>
    </footer>
  </div>
</template>
