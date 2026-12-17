<template>
  <teleport to="body">
    <transition name="lock-fade">
      <div v-if="locked" class="lock-mask">
        <div class="lock-card" role="dialog" aria-modal="true" aria-label="会话已锁定">
          <div class="lock-brand">
            <div class="lock-mark"><el-icon :size="26"><Lock /></el-icon></div>
          </div>
          <div class="lock-title font-serif">会话已锁定</div>
          <div class="lock-sub">长时间未操作，为保护体检数据安全，请重新输入登录密码</div>

          <div class="lock-user">
            <div class="lock-avatar">{{ auth.avatarText }}</div>
            <div class="lock-user-meta">
              <div class="lock-user-name">{{ auth.displayName }}</div>
              <div class="lock-user-role">
                {{ auth.roleText }}<template v-if="auth.user?.username"> · {{ auth.user.username }}</template>
              </div>
            </div>
          </div>

          <el-form @submit.prevent="onUnlock">
            <el-input
              ref="pwdRef"
              v-model="password"
              type="password"
              size="large"
              placeholder="请输入登录密码"
              :prefix-icon="Key"
              show-password
              autocomplete="current-password"
              @keyup.enter="onUnlock"
            />
            <div v-if="errorMsg" class="lock-error">
              <el-icon><WarningFilled /></el-icon><span>{{ errorMsg }}</span>
            </div>
            <el-button
              type="primary"
              class="lock-btn"
              size="large"
              :loading="loading"
              @click="onUnlock"
            >
              解锁并返回
            </el-button>
          </el-form>

          <div class="lock-foot">
            <span class="lock-logout" @click="onLogout">退出登录 / 切换账号</span>
          </div>
        </div>
      </div>
    </transition>
  </teleport>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { Lock, Key, WarningFilled } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'
import { useIdleLock } from '../composables/useIdleLock'

const auth = useAuthStore()
const router = useRouter()
const { locked, unlock } = useIdleLock()

const password = ref('')
const loading = ref(false)
const errorMsg = ref('')
const pwdRef = ref()

watch(locked, (v) => {
  if (v) {
    password.value = ''
    errorMsg.value = ''
    nextTick(() => pwdRef.value?.focus?.())
  }
})

async function onUnlock() {
  if (loading.value) return
  if (!password.value) {
    errorMsg.value = '请输入登录密码'
    return
  }
  loading.value = true
  errorMsg.value = ''
  try {
    // 复用登录接口校验密码；_skipAuthRedirect 让密码错误停留在锁屏，不被拦截器整页踢走
    await auth.login(auth.user?.username || '', password.value, { _skipAuthRedirect: true })
    password.value = ''
    unlock()
  } catch (e) {
    errorMsg.value = e?.response?.data?.message || e?.message || '解锁失败，请重试'
    password.value = ''
    nextTick(() => pwdRef.value?.focus?.())
  } finally {
    loading.value = false
  }
}

async function onLogout() {
  // 无状态 token：直接清本地会话并回登录页，避免锁屏态下后端 401 触发整页跳转
  auth.reset()
  unlock()
  router.replace('/login')
}
</script>

<style scoped>
.lock-mask {
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(11, 32, 26, 0.74);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}
.lock-card {
  width: 384px;
  max-width: calc(100vw - 40px);
  padding: 38px 34px 26px;
  border-radius: 18px;
  background: linear-gradient(180deg, #fbf8f1 0%, #f2ecdd 100%);
  border: 1px solid #e7e0d1;
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.45);
  text-align: center;
}
.lock-brand {
  display: flex;
  justify-content: center;
  margin-bottom: 16px;
}
.lock-mark {
  width: 54px;
  height: 54px;
  border-radius: 15px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  background: linear-gradient(135deg, #1e4d3f, #14352b);
  box-shadow: 0 10px 24px rgba(30, 77, 63, 0.35);
}
.lock-title {
  font-size: 23px;
  font-weight: 700;
  color: #14352b;
  letter-spacing: 3px;
}
.lock-sub {
  margin-top: 10px;
  font-size: 12.5px;
  line-height: 1.7;
  color: #6f7a73;
}
.lock-user {
  margin: 20px 0 18px;
  padding: 12px 14px;
  display: flex;
  align-items: center;
  gap: 12px;
  background: rgba(255, 255, 255, 0.66);
  border: 1px solid #e7e0d1;
  border-radius: 12px;
  text-align: left;
}
.lock-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif, serif);
  font-size: 18px;
  color: #f3ead6;
  background: linear-gradient(135deg, #2f6b57, #1e4d3f);
}
.lock-user-name {
  font-size: 14.5px;
  font-weight: 700;
  color: #1c3a30;
}
.lock-user-role {
  font-size: 11.5px;
  color: #8a7d69;
  margin-top: 3px;
}
.lock-card :deep(.el-input__wrapper) {
  border-radius: 10px;
  padding: 4px 14px;
}
.lock-card :deep(.el-input__inner) {
  height: 42px;
}
.lock-error {
  margin-top: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 12.5px;
  color: #c0392b;
}
.lock-btn {
  width: 100%;
  height: 45px;
  margin-top: 16px;
  font-size: 15px;
  letter-spacing: 6px;
  border: none;
  border-radius: 10px;
  background: linear-gradient(135deg, #1e4d3f, #14352b);
  box-shadow: 0 10px 22px rgba(30, 77, 63, 0.28);
}
.lock-btn:hover {
  background: linear-gradient(135deg, #2f6b57, #1e4d3f);
}
.lock-foot {
  margin-top: 18px;
}
.lock-logout {
  font-size: 12.5px;
  color: #8a7d69;
  cursor: pointer;
  transition: color 0.2s;
}
.lock-logout:hover {
  color: #9a7d42;
}
.lock-fade-enter-active,
.lock-fade-leave-active {
  transition: opacity 0.22s ease;
}
.lock-fade-enter-from,
.lock-fade-leave-to {
  opacity: 0;
}
</style>
