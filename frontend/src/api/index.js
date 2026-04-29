import axios from 'axios'

const request = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

request.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const msg = error.response?.data?.detail || error.message || '网络请求失败'
    return Promise.reject(new Error(msg))
  }
)

export function detectExpression(imageFile) {
  const formData = new FormData()
  formData.append('file', imageFile)
  return request.post('/detect', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export function sendChatMessage(message, sessionId, username) {
  return request.post('/chat', {
    message,
    session_id: sessionId || null,
    username: username || null,
  })
}

export function register(username, password) {
  return request.post('/auth/register', { username, password })
}

export function login(username, password) {
  return request.post('/auth/login', { username, password })
}

export function listChatSessions(username) {
  return request.get('/chat/sessions', { params: { username } })
}

export function getChatSession(sessionId, username) {
  return request.get(`/chat/sessions/${sessionId}`, { params: { username } })
}

export function createChatSession(username) {
  return request.post('/chat/sessions', null, { params: { username } })
}

export function renameChatSession(sessionId, username, title) {
  return request.patch(`/chat/sessions/${sessionId}`, { username, title })
}

export function createWeappBridgeTicket(username) {
  return request.post('/auth/weapp/bridge-ticket', { username })
}

export function createWeappCode(ticket, envVersion = 'trial') {
  return request.post('/auth/weapp/code', { ticket, env_version: envVersion })
}

export function deleteChatSession(sessionId, username) {
  return request.delete(`/chat/sessions/${sessionId}`, { params: { username } })
}

