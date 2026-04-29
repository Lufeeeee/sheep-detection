const { chat } = require('../../utils/api')

Page({
  data: {
    username: '',
    usernameText: '未登录',
    input: '',
    loading: false,
    messages: [
      { role: 'assistant', content: '您好，我是羊病专家助手，请描述羊只症状。', bubbleClass: 'bot msg-enter' },
    ],
  },

  onShow() {
    const user = wx.getStorageSync('weapp_user') || null
    const username = user && user.username ? user.username : ''
    this.setData({ username, usernameText: username || '未登录' })
  },

  onInput(e) {
    this.setData({ input: e.detail.value })
  },

  async send() {
    const text = (this.data.input || '').trim()
    if (!text || this.data.loading) return

    const nextMessages = this.data.messages.concat([
      { role: 'user', content: text, bubbleClass: 'user msg-enter' },
    ])
    this.setData({ messages: nextMessages, input: '', loading: true })

    try {
      const res = await chat(text, this.data.username)
      this.setData({
        messages: nextMessages.concat([
          { role: 'assistant', content: res.reply || '暂无回复', bubbleClass: 'bot msg-enter' },
        ]),
      })
    } catch (err) {
      this.setData({
        messages: nextMessages.concat([
          { role: 'assistant', content: `请求失败：${err.message}`, bubbleClass: 'bot msg-enter' },
        ]),
      })
    } finally {
      this.setData({ loading: false })
    }
  },
})
