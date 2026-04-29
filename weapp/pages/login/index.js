const { weappLogin } = require('../../utils/api')
const { parseTicketFromOptions } = require('../../utils/scene')

Page({
  data: {
    pageReady: false,
    loading: false,
    statusText: '请点击下方按钮登录',
    statusClass: 'status-ok',
    errorMsg: '',
  },

  onLoad(options) {
    const app = getApp()
    const savedBase = wx.getStorageSync('api_base_url')
    const ticket = parseTicketFromOptions(options)

    if (ticket) {
      wx.setStorageSync('weapp_ticket', ticket)
    }

    app.globalData.apiBaseUrl = savedBase || app.globalData.apiBaseUrl || 'http://127.0.0.1:8000'

    setTimeout(() => {
      this.setData({ pageReady: true })
    }, 120)
  },

  async handleLogin() {
    if (this.data.loading) return

    this.setData({ loading: true, errorMsg: '', statusText: '登录中...', statusClass: 'status-ok' })
    try {
      const res = await weappLogin({ ticket: wx.getStorageSync('weapp_ticket') || null })
      const app = getApp()
      app.globalData.user = res.user
      app.globalData.token = res.session_token || ''
      wx.setStorageSync('weapp_user', res.user)
      wx.setStorageSync('weapp_token', res.session_token || '')

      this.setData({ statusText: '登录成功，正在进入系统', statusClass: 'status-ok' })
      wx.switchTab({ url: '/pages/detect/index' })
    } catch (err) {
      this.setData({
        errorMsg: err.message || '登录失败，请稍后重试',
        statusText: '登录失败',
        statusClass: 'status-warn',
      })
    } finally {
      this.setData({ loading: false })
    }
  },
})
