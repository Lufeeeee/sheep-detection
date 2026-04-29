<script setup>
import { ref, nextTick, watch, onMounted } from 'vue'
import { marked } from 'marked'
import {
  sendChatMessage,
  listChatSessions,
  getChatSession,
  createChatSession,
  renameChatSession,
  deleteChatSession,
} from '../api/index.js'

const props = defineProps({
  username: { type: String, default: '' },
})

marked.setOptions({ gfm: true, breaks: true })

function formatTime(date) {
  return date.toTimeString().slice(0, 5)
}

function renderMarkdown(text) {
  return text ? marked.parse(text) : ''
}

const defaultMessages = () => ([
  {
    role: 'assistant',
    content: '您好！我是羊病专家助手。请描述您观察到的羊只症状，我将为您提供专业的诊断建议。',
    time: formatTime(new Date()),
  },
])

const messages = ref(defaultMessages())
const inputText = ref('')
const isLoading = ref(false)
const chatBodyRef = ref(null)

const sessions = ref([])
const activeSessionId = ref('')
const historyLoading = ref(false)

async function scrollToBottom() {
  await nextTick()
  if (chatBodyRef.value) chatBodyRef.value.scrollTop = chatBodyRef.value.scrollHeight
}

async function loadSessionDetail(sessionId) {
  if (!props.username || !sessionId) return
  const res = await getChatSession(sessionId, props.username)
  messages.value = res.session?.messages?.length ? res.session.messages : defaultMessages()
  activeSessionId.value = sessionId
  await scrollToBottom()
}

async function loadSessions(options = { keepCurrent: false }) {
  if (!props.username) {
    sessions.value = []
    activeSessionId.value = ''
    messages.value = defaultMessages()
    return
  }

  historyLoading.value = true
  try {
    const res = await listChatSessions(props.username)
    sessions.value = res.sessions || []

    if (sessions.value.length === 0) {
      const created = await createChatSession(props.username)
      sessions.value = [{ id: created.session.id, title: created.session.title, updated_at: created.session.updated_at }]
      activeSessionId.value = created.session.id
      messages.value = created.session.messages || defaultMessages()
      return
    }

    if (options.keepCurrent && activeSessionId.value && sessions.value.some(s => s.id === activeSessionId.value)) {
      await loadSessionDetail(activeSessionId.value)
    } else {
      activeSessionId.value = sessions.value[0].id
      await loadSessionDetail(activeSessionId.value)
    }
  } catch (err) {
    console.error(err)
  } finally {
    historyLoading.value = false
  }
}

async function handleCreateSession() {
  if (!props.username) return
  try {
    const res = await createChatSession(props.username)
    sessions.value = [{ id: res.session.id, title: res.session.title, updated_at: res.session.updated_at }, ...sessions.value]
    activeSessionId.value = res.session.id
    messages.value = res.session.messages || defaultMessages()
    await scrollToBottom()
  } catch (err) {
    console.error(err)
  }
}

// 自定义弹窗状态
const dialog = ref({ show: false, type: '', title: '', message: '', target: null, inputVal: '' })

function showConfirm(title, message, target) {
  return new Promise((resolve) => {
    dialog.value = { show: true, type: 'confirm', title, message, target, inputVal: '', resolve }
  })
}

function showPrompt(title, defaultVal) {
  return new Promise((resolve) => {
    dialog.value = { show: true, type: 'prompt', title, message: '', target: null, inputVal: defaultVal || '', resolve }
  })
}

function dialogConfirm() {
  const resolve = dialog.value.resolve
  const val = dialog.value.type === 'prompt' ? dialog.value.inputVal : true
  dialog.value = { show: false, type: '', title: '', message: '', target: null, inputVal: '' }
  resolve(val)
}

function dialogCancel() {
  const resolve = dialog.value.resolve
  dialog.value = { show: false, type: '', title: '', message: '', target: null, inputVal: '' }
  resolve(dialog.value.type === 'prompt' ? null : false)
}

async function handleRenameSession(s) {
  const newTitle = await showPrompt('重命名会话', s.title || '新会话')
  if (newTitle === null) return
  const title = newTitle.trim()
  if (!title) return
  try {
    await renameChatSession(s.id, props.username, title)
    await loadSessions({ keepCurrent: true })
  } catch (err) {
    console.error(err)
  }
}

async function handleDeleteSession(s) {
  const ok = await showConfirm('删除会话', `确认删除会话「${s.title}」吗？此操作不可撤销。`, s)
  if (!ok) return
  try {
    await deleteChatSession(s.id, props.username)
    if (activeSessionId.value === s.id) activeSessionId.value = ''
    await loadSessions({ keepCurrent: false })
  } catch (err) {
    console.error(err)
  }
}

// 打字状态标志（打字中不渲染 Markdown，避免卡顿）
const typingMsgIndex = ref(-1)

function renderMsgMarkdown(msg, idx) {
  // 打字过程中显示纯文本，打字完成后渲染 Markdown
  if (idx === typingMsgIndex.value) return msg.content
  return renderMarkdown(msg.content)
}

async function typeAssistantMessage(fullText) {
  const newIdx = messages.value.length
  messages.value.push({ role: 'assistant', content: '', time: formatTime(new Date()) })
  typingMsgIndex.value = newIdx

  const len = fullText.length
  const batchSize = 3  // 每次渲染多个字符，更流畅
  for (let i = 1; i <= len; i += batchSize) {
    messages.value[newIdx] = {
      ...messages.value[newIdx],
      content: fullText.slice(0, Math.min(i, len)),
    }
    if (i % 30 === 0 || i >= len) await scrollToBottom()
    await new Promise((r) => setTimeout(r, 30))
  }
  // 打字完成：确保内容完整，然后切换到 Markdown 渲染
  messages.value[newIdx] = { ...messages.value[newIdx], content: fullText }
  typingMsgIndex.value = -1
  await scrollToBottom()
}

async function sendMessage() {
  const text = inputText.value.trim()
  if (!text || isLoading.value) return

  if (!props.username) {
    messages.value.push({ role: 'assistant', content: '请先登录后再使用历史问诊功能。', time: formatTime(new Date()), isError: true })
    await scrollToBottom()
    return
  }

  messages.value.push({ role: 'user', content: text, time: formatTime(new Date()) })
  inputText.value = ''
  isLoading.value = true
  await scrollToBottom()

  try {
    const res = await sendChatMessage(text, activeSessionId.value, props.username)
    if (res.session_id) activeSessionId.value = res.session_id
    isLoading.value = false   // 先关 loading 气泡，再开始打字
    await typeAssistantMessage(res.reply)
    await loadSessions({ keepCurrent: true })
  } catch (err) {
    messages.value.push({ role: 'assistant', content: `抱歉，请求失败：${err.message}，请稍后重试。`, time: formatTime(new Date()), isError: true })
    isLoading.value = false
  }
}

function onKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendMessage()
  }
}

watch(() => props.username, async () => {
  await loadSessions()
}, { immediate: true })

onMounted(loadSessions)
</script>

<template>
  <div class="h-full grid grid-cols-12 gap-3">
    <aside class="col-span-12 md:col-span-4 rounded-xl border border-slate-700/80 bg-slate-900/70 p-3 flex flex-col min-h-0">
      <div class="flex items-center justify-between mb-3">
        <p class="text-sm font-semibold text-slate-100">历史会话</p>
        <button @click="handleCreateSession" :disabled="!username" class="text-xs px-2 py-1 rounded-md bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:text-slate-400">新建</button>
      </div>

      <p v-if="!username" class="text-xs text-slate-500 mb-2">登录后可保存和查看历史问诊</p>
      <p v-else-if="historyLoading" class="text-xs text-slate-500 mb-2">加载会话中...</p>

      <div class="space-y-2 overflow-y-auto pr-1 min-h-0">
        <div
          v-for="s in sessions"
          :key="s.id"
          class="w-full px-2.5 py-2 rounded-lg border transition"
          :class="s.id === activeSessionId ? 'border-blue-500/60 bg-blue-500/10' : 'border-slate-700 bg-slate-800/70'"
        >
          <button @click="loadSessionDetail(s.id)" class="w-full text-left">
            <p class="text-xs font-medium truncate" :class="s.id === activeSessionId ? 'text-blue-200' : 'text-slate-300'">{{ s.title }}</p>
            <p class="text-[11px] text-slate-500 mt-1">{{ s.updated_at?.replace('T', ' ').slice(0, 16) }}</p>
          </button>
          <div class="mt-2 flex gap-2">
            <button @click="handleRenameSession(s)" class="text-[11px] px-2 py-0.5 rounded border border-slate-600 text-slate-300 hover:bg-slate-700">重命名</button>
            <button @click="handleDeleteSession(s)" class="text-[11px] px-2 py-0.5 rounded border border-red-400/40 text-red-300 hover:bg-red-500/10">删除</button>
          </div>
        </div>
      </div>
    </aside>

    <div class="col-span-12 md:col-span-8 flex flex-col h-full min-h-0">
      <div class="flex items-center gap-3 mb-4">
        <div class="w-9 h-9 rounded-xl bg-blue-500/15 flex items-center justify-center">
          <svg class="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-4 4v-4z"/>
          </svg>
        </div>
        <div>
          <h2 class="text-base font-semibold text-white">专家问诊对话</h2>
          <p class="text-xs text-slate-400 mt-0.5">AI 辅助羊病诊断建议</p>
        </div>
        <div class="ml-auto flex items-center gap-1.5">
          <span class="w-2 h-2 rounded-full bg-green-400 animate-pulse"></span>
          <span class="text-xs text-slate-400">在线</span>
        </div>
      </div>

      <div ref="chatBodyRef" class="flex-1 overflow-y-auto space-y-4 pr-1 min-h-0">
        <div v-for="(msg, idx) in messages" :key="idx" class="flex gap-2.5 chat-bubble-enter" :class="msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'">
          <div class="w-8 h-8 rounded-full flex-shrink-0 flex items-center justify-center text-sm font-bold" :class="msg.role === 'user' ? 'bg-blue-500/30 text-blue-300' : 'bg-green-500/20 text-green-400'">{{ msg.role === 'user' ? '我' : '专' }}</div>
          <div class="max-w-[82%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed" :class="msg.role === 'user' ? 'bg-blue-600 text-white rounded-tr-sm' : msg.isError ? 'bg-red-500/15 border border-red-500/30 text-red-300 rounded-tl-sm' : 'bg-slate-700/70 text-slate-200 rounded-tl-sm'">
            <p v-if="msg.role === 'user'" class="whitespace-pre-wrap">{{ msg.content }}</p>
            <div v-else-if="typingMsgIndex === idx" class="whitespace-pre-wrap text-slate-200 typing-cursor">{{ msg.content }}</div>
            <div v-else class="markdown-body" v-html="renderMarkdown(msg.content)" />
            <p class="text-xs mt-1 opacity-50 text-right">{{ msg.time }}</p>
          </div>
        </div>

        <div v-if="isLoading" class="flex gap-2.5 flex-row">
          <div class="w-8 h-8 rounded-full flex-shrink-0 flex items-center justify-center text-sm font-bold bg-green-500/20 text-green-400">专</div>
          <div class="rounded-2xl rounded-tl-sm px-4 py-3 bg-slate-700/70">
            <div class="flex items-center gap-1.5">
              <span class="text-xs text-slate-400">专家正在思考</span>
              <span class="flex gap-1">
                <span class="w-1.5 h-1.5 rounded-full bg-green-400 animate-bounce" style="animation-delay:0ms"></span>
                <span class="w-1.5 h-1.5 rounded-full bg-green-400 animate-bounce" style="animation-delay:150ms"></span>
                <span class="w-1.5 h-1.5 rounded-full bg-green-400 animate-bounce" style="animation-delay:300ms"></span>
              </span>
            </div>
          </div>
        </div>
      </div>

      <p class="text-xs text-slate-600 text-center my-2">* AI 建议仅供参考，不构成专业兽医诊断，请结合实际情况咨询执业兽医</p>

      <div class="flex gap-2 items-end">
        <textarea v-model="inputText" @keydown="onKeydown" :disabled="isLoading || !username" rows="2" :placeholder="username ? '请描述羊只症状，如：抽搐、磨牙、食欲不振…（Enter 发送，Shift+Enter 换行）' : '请先登录后使用问诊与历史会话功能'" class="flex-1 resize-none rounded-xl px-4 py-2.5 text-sm bg-slate-800 border border-slate-600 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors duration-200 disabled:opacity-50"/>
        <button @click="sendMessage" :disabled="isLoading || !inputText.trim() || !username" class="h-10 px-5 rounded-xl text-sm font-medium transition-all duration-200" :class="isLoading || !inputText.trim() || !username ? 'bg-slate-700 text-slate-500 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-500 text-white shadow-lg shadow-blue-500/20'">发送</button>
      </div>
    </div>
  </div>

  <!-- 自定义确认/输入弹窗 -->
  <transition name="dialog-fade">
    <div v-if="dialog.show" class="fixed inset-0 z-50 flex items-center justify-center p-4" @click.self="dialogCancel">
      <div class="absolute inset-0 bg-black/50 backdrop-blur-sm"></div>
      <div class="relative w-full max-w-sm rounded-2xl border border-slate-700/80 bg-slate-900 shadow-2xl shadow-black/60 p-5">
        <div class="flex items-start gap-3 mb-4">
          <div
            class="w-9 h-9 rounded-xl flex-shrink-0 flex items-center justify-center"
            :class="dialog.type === 'confirm' ? 'bg-red-500/15' : 'bg-blue-500/15'"
          >
            <svg v-if="dialog.type === 'confirm'" class="w-5 h-5 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
            </svg>
            <svg v-else class="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/>
            </svg>
          </div>
          <div class="flex-1">
            <p class="text-sm font-semibold text-white">{{ dialog.title }}</p>
            <p v-if="dialog.message" class="text-xs text-slate-400 mt-1">{{ dialog.message }}</p>
          </div>
        </div>

        <input
          v-if="dialog.type === 'prompt'"
          v-model="dialog.inputVal"
          type="text"
          class="w-full px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-slate-100 text-sm outline-none focus:border-blue-500 transition mb-4"
          @keydown.enter="dialogConfirm"
          @keydown.esc="dialogCancel"
          autofocus
        />

        <div class="flex gap-2 justify-end">
          <button
            @click="dialogCancel"
            class="px-4 py-2 text-xs rounded-lg border border-slate-600 text-slate-300 hover:bg-slate-800 transition"
          >取消</button>
          <button
            @click="dialogConfirm"
            class="px-4 py-2 text-xs rounded-lg font-medium transition"
            :class="dialog.type === 'confirm'
              ? 'bg-red-600 hover:bg-red-500 text-white'
              : 'bg-blue-600 hover:bg-blue-500 text-white'"
          >{{ dialog.type === 'confirm' ? '确认删除' : '确认' }}</button>
        </div>
      </div>
    </div>
  </transition>
</template>

<style scoped>
.chat-bubble-enter { animation: fadeSlideIn 0.3s ease-out; }
@keyframes fadeSlideIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }

/* 打字光标效果 */
.typing-cursor::after {
  content: '|';
  display: inline-block;
  margin-left: 1px;
  animation: blink 0.6s step-end infinite;
  color: #4ade80;
  font-weight: 300;
}
@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

/* 弹窗动画 */
.dialog-fade-enter-active, .dialog-fade-leave-active { transition: opacity 0.2s ease; }
.dialog-fade-enter-from, .dialog-fade-leave-to { opacity: 0; }
.dialog-fade-enter-active .relative, .dialog-fade-leave-active .relative { transition: transform 0.2s ease; }
.dialog-fade-enter-from .relative { transform: scale(0.95) translateY(8px); }
.dialog-fade-leave-to .relative { transform: scale(0.95) translateY(8px); }


.markdown-body :deep(h1), .markdown-body :deep(h2), .markdown-body :deep(h3) { font-weight: 600; margin: 0.6em 0 0.3em; color: #e2e8f0; line-height: 1.4; }
.markdown-body :deep(h1) { font-size: 1.1em; }
.markdown-body :deep(h2) { font-size: 1.0em; }
.markdown-body :deep(h3) { font-size: 0.95em; }
.markdown-body :deep(p) { margin: 0.3em 0; line-height: 1.7; }
.markdown-body :deep(ul), .markdown-body :deep(ol) { margin: 0.4em 0; padding-left: 1.4em; }
.markdown-body :deep(li) { margin: 0.2em 0; line-height: 1.6; }
.markdown-body :deep(code) { background: rgba(148, 163, 184, 0.12); color: #7dd3fc; padding: 0.1em 0.4em; border-radius: 4px; font-size: 0.85em; font-family: 'Fira Code', 'Consolas', monospace; }
.markdown-body :deep(pre) { background: rgba(15, 23, 42, 0.8); border: 1px solid rgba(148, 163, 184, 0.1); border-radius: 8px; padding: 0.8em 1em; overflow-x: auto; margin: 0.6em 0; }
.markdown-body :deep(pre code) { background: none; padding: 0; font-size: 0.82em; color: #e2e8f0; }
</style>
