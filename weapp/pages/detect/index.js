const { detectByTempFile } = require('../../utils/api')

Page({
  data: {
    username: '',
    usernameText: '未登录',
    imagePath: '',
    detecting: false,
    result: null,
    resultConfidenceText: '',
    resultModeText: '',
    errorMsg: '',
  },

  onShow() {
    const user = wx.getStorageSync('weapp_user') || null
    const username = user && user.username ? user.username : ''
    this.setData({
      username,
      usernameText: username || '未登录',
    })
  },

  chooseImage() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['camera', 'album'],
      success: (res) => {
        const item = res.tempFiles && res.tempFiles[0]
        if (!item || !item.tempFilePath) return
        this.setData({ imagePath: item.tempFilePath, result: null, resultConfidenceText: '', resultModeText: '', errorMsg: '' })
      },
      fail: (err) => {
        this.setData({ errorMsg: err.errMsg || '选择图片失败' })
      },
    })
  },

  async runDetect() {
    if (this.data.detecting || !this.data.imagePath) return
    this.setData({ detecting: true, errorMsg: '', result: null, resultConfidenceText: '', resultModeText: '' })
    try {
      const res = await detectByTempFile(this.data.imagePath)
      const confidence = typeof res.confidence === 'number' ? `${(res.confidence * 100).toFixed(1)}%` : '-'
      const mode = res.detail && res.detail.mode ? res.detail.mode : '-'
      this.setData({
        result: res,
        resultConfidenceText: confidence,
        resultModeText: mode,
      })
    } catch (err) {
      this.setData({ errorMsg: err.message || '检测失败' })
    } finally {
      this.setData({ detecting: false })
    }
  },

  toChat() {
    wx.switchTab({ url: '/pages/chat/index' })
  },
})
