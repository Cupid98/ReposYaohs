<template>
  <div class="security-setting">
    <el-card class="sec-card" shadow="never">
      <template #header>
        <div class="card-head">
          <el-icon class="card-icon"><Lock /></el-icon>
          <div>
            <div class="card-title">会话空闲锁定</div>
            <div class="card-sub">工作站长时间无操作时自动锁屏，保护体检数据与患者隐私</div>
          </div>
        </div>
      </template>

      <el-form label-width="150px" class="sec-form">
        <el-form-item label="启用自动锁屏">
          <el-switch v-model="enabled" />
          <span class="hint">开启后，无操作达到设定时长即锁定当前会话，需密码解锁</span>
        </el-form-item>

        <template v-if="enabled">
          <el-form-item label="空闲锁定时长">
            <el-input-number
              v-model="minutes"
              :min="MIN_MINUTES"
              :max="MAX_MINUTES"
              :step="5"
              controls-position="right"
            />
            <span class="unit">分钟</span>
            <el-radio-group v-model="minutes" class="quick-group">
              <el-radio-button v-for="m in QUICK" :key="m" :value="m">{{ m }} 分钟</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label=" ">
            <span class="hint">常用档位 5 / 10 / 15 / 30 / 60 分钟，也可在 {{ MIN_MINUTES }}–{{ MAX_MINUTES }} 分钟间自定义；默认 30 分钟。</span>
          </el-form-item>
        </template>

        <el-form-item>
          <el-button type="primary" :loading="saving" @click="onSave">保存设置</el-button>
          <el-button @click="onPreviewLock">立即锁定预览</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="sec-card" shadow="never">
      <template #header>
        <div class="card-head">
          <el-icon class="card-icon"><InfoFilled /></el-icon>
          <div class="card-title">说明与边界</div>
        </div>
      </template>
      <ul class="note-list">
        <li>锁屏为界面级会话保护：解锁需输入当前账号密码，解锁后原样回到当前页面与未保存的表单现场；刷新页面后仍需解锁。</li>
        <li>本配置保存在当前浏览器（本机工作站），保存后下一次空闲检测即时生效，无需重启系统。</li>
        <li>系统另有「连续登录失败 5 次锁定 30 分钟」的防暴力破解策略，与本空闲锁屏相互独立。</li>
        <li>若需全院工作站统一策略并持久化到数据库、或服务端空闲超时强制下线，可另行接入系统参数表与后端会话续期（涉及写库，执行前会先列出清单确认）。</li>
      </ul>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Lock, InfoFilled } from '@element-plus/icons-vue'
import { useIdleLock } from '../../composables/useIdleLock'

const {
  lock,
  isIdleEnabled,
  resolveIdleMinutes,
  saveIdleConfig,
  DEFAULT_IDLE_MINUTES,
  MIN_IDLE_MINUTES,
  MAX_IDLE_MINUTES,
} = useIdleLock()

const QUICK = [5, 10, 15, 30, 60]
const MIN_MINUTES = MIN_IDLE_MINUTES
const MAX_MINUTES = MAX_IDLE_MINUTES

const enabled = ref(true)
const minutes = ref(DEFAULT_IDLE_MINUTES)
const saving = ref(false)

onMounted(() => {
  enabled.value = isIdleEnabled()
  minutes.value = resolveIdleMinutes()
})

function onSave() {
  if (enabled.value && (!Number.isFinite(minutes.value) || minutes.value < MIN_MINUTES || minutes.value > MAX_MINUTES)) {
    ElMessage.warning(`请输入 ${MIN_MINUTES}–${MAX_MINUTES} 之间的锁定时长（分钟）`)
    return
  }
  saving.value = true
  try {
    saveIdleConfig({ enabled: enabled.value, minutes: minutes.value })
    ElMessage.success(enabled.value ? `已保存：空闲 ${minutes.value} 分钟后自动锁屏` : '已关闭空闲自动锁屏')
  } finally {
    saving.value = false
  }
}

function onPreviewLock() {
  // 全局锁屏遮罩由 MainLayout 挂载，lock() 后立即覆盖当前设置页
  lock()
}
</script>

<style scoped>
.security-setting {
  max-width: 840px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.sec-card {
  border-radius: 14px;
  border: 1px solid var(--c-line, #e7e0d1);
}
.sec-card :deep(.el-card__header) {
  padding: 16px 22px;
}
.card-head {
  display: flex;
  align-items: center;
  gap: 12px;
}
.card-icon {
  font-size: 22px;
  color: var(--c-primary-deep, #1e4d3f);
}
.card-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--c-ink, #1c3a30);
}
.card-sub {
  font-size: 12.5px;
  color: var(--c-muted, #6f7a73);
  margin-top: 3px;
}
.sec-form {
  margin-top: 6px;
}
.unit {
  margin: 0 12px 0 8px;
  color: var(--c-muted, #6f7a73);
  font-size: 13px;
}
.quick-group {
  margin-left: 14px;
}
.hint {
  margin-left: 12px;
  font-size: 12.5px;
  color: var(--c-muted, #8a7d69);
}
.note-list {
  margin: 0;
  padding-left: 20px;
  color: var(--c-muted, #5f6b64);
  font-size: 13px;
  line-height: 1.9;
}
</style>
