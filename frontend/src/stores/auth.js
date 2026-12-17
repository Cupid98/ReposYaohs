import { defineStore } from 'pinia'
import { login as apiLogin, logout as apiLogout, getProfile } from '../api/auth'

const STORAGE_KEY = 'tjk-auth'

function loadPersisted() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {}
  } catch (e) {
    return {}
  }
}

/**
 * 认证与权限 store。
 * token / user / permissions / roles 持久化到 localStorage，刷新后保持登录；
 * 后端接口兜底鉴权，前端 permissions 仅用于菜单与路由的显隐。
 */
export const useAuthStore = defineStore('auth', {
  state: () => {
    const saved = loadPersisted()
    return {
      token: saved.token || '',
      user: saved.user || null,
      permissions: saved.permissions || [],
      roles: saved.roles || [],
      isAdmin: !!saved.isAdmin,
    }
  },
  getters: {
    isLoggedIn: (s) => !!s.token,
    displayName: (s) => s.user?.real_name || s.user?.username || '用户',
    roleText: (s) => (s.user?.roles || []).map((r) => r.role_name).join('、') || '操作员',
    avatarText: (s) => (s.user?.real_name || s.user?.username || '用').slice(0, 1),
    hasPerm: (s) => (code) => s.isAdmin || s.permissions.includes(code),
  },
  actions: {
    async login(username, password, config = {}) {
      const data = await apiLogin({ username, password }, config)
      this.token = data.token
      this.user = data.user
      this.permissions = data.user.permissions || []
      this.roles = (data.user.roles || []).map((r) => r.role_code)
      this.isAdmin = !!data.user.is_admin
      this.persist()
      return data
    },
    async fetchProfile() {
      const u = await getProfile()
      this.user = u
      this.permissions = u.permissions || []
      this.roles = (u.roles || []).map((r) => r.role_code)
      this.isAdmin = !!u.is_admin
      this.persist()
      return u
    },
    async logout() {
      try {
        await apiLogout()
      } catch (e) {
        /* 即使后端登出失败也清理本地态 */
      }
      this.reset()
    },
    reset() {
      this.token = ''
      this.user = null
      this.permissions = []
      this.roles = []
      this.isAdmin = false
      try {
        localStorage.removeItem(STORAGE_KEY)
      } catch (e) {
        /* ignore */
      }
    },
    persist() {
      try {
        localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            token: this.token,
            user: this.user,
            permissions: this.permissions,
            roles: this.roles,
            isAdmin: this.isAdmin,
          }),
        )
      } catch (e) {
        /* 存储满或隐私模式忽略 */
      }
    },
  },
})
