const APPID = 'wx01781600550a4f58'

function getBaseUrl() {
  const app = getApp()
  return app.globalData.apiBaseUrl
}

function request({ url, method = 'GET', data = null, header = {} }) {
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${getBaseUrl()}${url}`,
      method,
      data,
      header,
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
        } else {
          const msg = res.data?.detail || `请求失败(${res.statusCode})`
          reject(new Error(msg))
        }
      },
      fail: (err) => reject(new Error(err.errMsg || '网络错误')),
    })
  })
}

function post(url, data) {
  return request({ url, method: 'POST', data })
}

function get(url) {
  return request({ url, method: 'GET' })
}

function weappLogin({ ticket }) {
  return new Promise((resolve, reject) => {
    wx.login({
      success: async (loginRes) => {
        try {
          const payload = {
            appid: APPID,
            code: loginRes.code || `dev_${Date.now()}`,
            ticket: ticket || wx.getStorageSync('weapp_ticket') || null,
          }
          const data = await post('/api/auth/weapp/login', payload)
          resolve(data)
        } catch (err) {
          reject(err)
        }
      },
      fail: (err) => reject(new Error(err.errMsg || '微信登录失败')),
    })
  })
}

function detectByTempFile(tempFilePath) {
  return new Promise((resolve, reject) => {
    wx.uploadFile({
      url: `${getBaseUrl()}/api/detect`,
      filePath: tempFilePath,
      name: 'file',
      success: (res) => {
        try {
          const data = JSON.parse(res.data || '{}')
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(data)
          } else {
            reject(new Error(data.detail || `检测失败(${res.statusCode})`))
          }
        } catch {
          reject(new Error('检测响应解析失败'))
        }
      },
      fail: (err) => reject(new Error(err.errMsg || '上传失败')),
    })
  })
}

function chat(message, username) {
  return post('/api/chat', {
    message,
    username,
    session_id: null,
  })
}

module.exports = {
  APPID,
  get,
  post,
  weappLogin,
  detectByTempFile,
  chat,
}
