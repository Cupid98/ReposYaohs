import axios from 'axios'
import { ElMessage } from 'element-plus'

// 统一 axios 实例：baseURL 走 Vite 代理 /api -> FastAPI 8000
const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  timeout: 15000,
})

// 请求拦截：附带登录 token
request.interceptors.request.use((config) => {
  try {
    const raw = localStorage.getItem('tjk-auth')
    const token = raw ? JSON.parse(raw)?.token : ''
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
  } catch (e) {
    /* 本地缓存损坏时忽略，由后端返回 401 再处理 */
  }
  return config
})

request.interceptors.response.use(
  (response) => {
    const data = response.data
    if (data && typeof data === 'object' && 'code' in data) {
      if (data.code === 0) return data.data
      // 显式跳过全局错误提示的请求（如锁屏解锁）由调用方内联处理
      if (!response.config?._skipAuthRedirect) ElMessage.error(data.message || '请求失败')
      return Promise.reject(new Error(data.message || '业务错误'))
    }
    return data
  },
  (error) => {
    // 显式标记 _skipAuthRedirect 的请求（如锁屏解锁）不做全局提示/登出跳转，交由调用方处理
    if (error.config?._skipAuthRedirect) return Promise.reject(error)

    const status = error.response?.status
    const msg = error.response?.data?.message || error.message || '网络异常'

    if (status === 401) {
      // 登录页自身的 401（用户名/密码错误）只提示，不做跳转
      if (!window.location.pathname.startsWith('/login')) {
        try {
          localStorage.removeItem('tjk-auth')
        } catch (e) {
          /* ignore */
        }
        ElMessage.error('登录状态已过期，请重新登录')
        const redirect = encodeURIComponent(window.location.pathname + window.location.search)
        window.location.href = `/login?redirect=${redirect}`
      } else {
        ElMessage.error(msg)
      }
      return Promise.reject(error)
    }

    if (status === 503) {
      // 数据库未就绪时各页面有演示数据兜底，避免全局红条干扰，仅记录控制台
      console.warn('[api] 数据库未就绪：', msg)
    } else if (status && status >= 500) {
      ElMessage.error('服务异常：' + msg)
    } else {
      ElMessage.error(msg)
    }
    return Promise.reject(error)
  },
)

export default request
