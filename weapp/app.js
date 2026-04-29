App({
  globalData: {
    apiBaseUrl: 'http://127.0.0.1:8000',
    appid: 'wx01781600550a4f58',
    user: null,
    token: ''
  },
  onLaunch() {
    const user = wx.getStorageSync('weapp_user') || null
    const token = wx.getStorageSync('weapp_token') || ''
    this.globalData.user = user
    this.globalData.token = token
  }
})
