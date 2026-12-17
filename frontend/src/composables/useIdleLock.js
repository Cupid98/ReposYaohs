import { ref } from 'vue'
import { useAuthStore } from '../stores/auth'

/**
 * 会话空闲自动锁屏（前端会话级安全，不依赖后端、不写库）。
 * - 默认启用，无操作超过阈值（默认 30 分钟）即锁定；
 * - 阈值与开关存 localStorage（tjk-idle-minutes / tjk-idle-enabled），可在「维护设置 → 安全设置」可视化配置；
 * - 锁定标记存 sessionStorage['tjk-locked']，同标签刷新后恢复锁屏，避免刷新绕过；
 * - 锁屏为全屏遮罩，不卸载 <router-view>，解锁后原样回到当前页面与表单现场。
 */
const IDLE_MINUTES_KEY = 'tjk-idle-minutes'
const IDLE_ENABLED_KEY = 'tjk-idle-enabled'
const LOCK_FLAG_KEY = 'tjk-locked'
const DEFAULT_IDLE_MINUTES = 30
const MIN_IDLE_MINUTES = 1
const MAX_IDLE_MINUTES = 480
const CHECK_INTERVAL_MS = 10_000
const EVENT_THROTTLE_MS = 1_000

const locked = ref(false)
let started = false
let timer = null
let lastActiveAt = Date.now()
let lastEventTs = 0

// 默认启用；仅当显式置为 '0' 时关闭自动锁屏
function isIdleEnabled() {
  try {
    return localStorage.getItem(IDLE_ENABLED_KEY) !== '0'
  } catch (e) {
    return true
  }
}

function resolveIdleMinutes() {
  const v = Number(localStorage.getItem(IDLE_MINUTES_KEY))
  // 非法/越界/小于最小粒度的脏值（如 0、0.05、999）回退默认，避免被钳到 1 或误判
  if (!Number.isFinite(v) || v < MIN_IDLE_MINUTES || v > MAX_IDLE_MINUTES) return DEFAULT_IDLE_MINUTES
  return Math.floor(v)
}

function resolveIdleMs() {
  if (!isIdleEnabled()) return null
  return resolveIdleMinutes() * 60_000
}

// 设置页保存配置：写入本机 localStorage，并从保存时刻重新计时空闲
function saveIdleConfig({ enabled = true, minutes = DEFAULT_IDLE_MINUTES } = {}) {
  try {
    localStorage.setItem(IDLE_ENABLED_KEY, enabled ? '1' : '0')
    const m = Math.min(MAX_IDLE_MINUTES, Math.max(MIN_IDLE_MINUTES, Number(minutes) || DEFAULT_IDLE_MINUTES))
    localStorage.setItem(IDLE_MINUTES_KEY, String(m))
  } catch (e) {
    /* 隐私模式等场景忽略 */
  }
  lastActiveAt = Date.now()
  lastEventTs = 0
}

function markActive() {
  // 锁屏后密码框内的操作不计入活跃，必须显式解锁才能恢复
  if (locked.value) return
  const now = Date.now()
  if (now - lastEventTs < EVENT_THROTTLE_MS) return
  lastEventTs = now
  lastActiveAt = now
}

function lock() {
  if (locked.value) return
  const auth = useAuthStore()
  if (!auth.isLoggedIn) return
  locked.value = true
  try {
    sessionStorage.setItem(LOCK_FLAG_KEY, '1')
  } catch (e) {
    /* 隐私模式等场景忽略 */
  }
}

function unlock() {
  locked.value = false
  lastActiveAt = Date.now()
  lastEventTs = 0
  try {
    sessionStorage.removeItem(LOCK_FLAG_KEY)
  } catch (e) {
    /* ignore */
  }
}

function checkIdle() {
  if (locked.value) return
  const auth = useAuthStore()
  if (!auth.isLoggedIn) return
  const idleMs = resolveIdleMs()
  if (idleMs == null) return // 已关闭自动锁屏
  if (Date.now() - lastActiveAt >= idleMs) lock()
}

const ACTIVE_EVENTS = ['pointerdown', 'keydown', 'click', 'scroll', 'touchstart']

function start() {
  if (started) return
  const auth = useAuthStore()
  if (!auth.isLoggedIn) return
  started = true
  lastActiveAt = Date.now()
  lastEventTs = 0

  // 同标签刷新后恢复锁定（sessionStorage 随标签页生命周期，关闭标签即清除）
  try {
    if (sessionStorage.getItem(LOCK_FLAG_KEY) === '1') locked.value = true
  } catch (e) {
    /* ignore */
  }

  ACTIVE_EVENTS.forEach((ev) => window.addEventListener(ev, markActive, { passive: true }))
  timer = setInterval(checkIdle, CHECK_INTERVAL_MS)

  if (import.meta.env.DEV) {
    // 开发/演示调试钩子：控制台执行 window.__idleLock.lock() 可立即锁屏验收
    window.__idleLock = {
      lock,
      unlock,
      get locked() {
        return locked.value
      },
      setIdleMinutes(min) {
        try {
          localStorage.setItem(IDLE_MINUTES_KEY, String(min))
        } catch (e) {
          /* ignore */
        }
      },
    }
  }
}

function stop() {
  if (!started) return
  started = false
  ACTIVE_EVENTS.forEach((ev) => window.removeEventListener(ev, markActive))
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

export function useIdleLock() {
  return {
    locked,
    lock,
    unlock,
    start,
    stop,
    isIdleEnabled,
    resolveIdleMinutes,
    saveIdleConfig,
    IDLE_MINUTES_KEY,
    IDLE_ENABLED_KEY,
    DEFAULT_IDLE_MINUTES,
    MIN_IDLE_MINUTES,
    MAX_IDLE_MINUTES,
  }
}
