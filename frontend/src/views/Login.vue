<template>
  <div class="login-page">
    <!-- 左侧品牌视觉区 -->
    <div class="login-hero">
      <div class="hero-glow"></div>
      <div class="hero-ring hero-ring-1"></div>
      <div class="hero-ring hero-ring-2"></div>
      <div class="hero-inner">
        <div class="hero-brand">
          <div class="hero-mark"><el-icon><Plus /></el-icon></div>
          <div class="hero-brand-text">
            <div class="hero-name font-serif">体检康</div>
            <div class="hero-sub">体检管理系统 · HEALTH CHECK CLOUD</div>
          </div>
        </div>

        <h1 class="hero-title font-serif">一站式健康体检<br />数字化管理平台</h1>
        <p class="hero-desc">
          覆盖登记、收费、科室检查、总检审核、报告发放与健康证 / 培训证办理的全流程闭环，
          让体检业务更规范、更高效。
        </p>

        <ul class="hero-features">
          <li><el-icon><Check /></el-icon><span>体检流程闭环 · 科室协同录入</span></li>
          <li><el-icon><Check /></el-icon><span>健康证 / 培训证批量打印</span></li>
          <li><el-icon><Check /></el-icon><span>多维统计分析 · 分级权限安全</span></li>
        </ul>

        <div class="hero-footer">© 2026 体检康 · 体检中心数字化解决方案</div>
      </div>
    </div>

    <!-- 右侧登录表单区 -->
    <div class="login-panel">
      <div class="login-card">
        <div class="card-head">
          <div class="card-title font-serif">欢迎登录</div>
          <div class="card-sub">请使用工作人员账号登录系统</div>
        </div>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          size="large"
          @submit.prevent="onSubmit"
        >
          <el-form-item prop="username">
            <el-input
              v-model="form.username"
              placeholder="请输入账号"
              :prefix-icon="User"
              clearable
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              :prefix-icon="Lock"
              show-password
              @keyup.enter="onSubmit"
            />
          </el-form-item>
          <el-button
            type="primary"
            class="login-btn"
            :loading="loading"
            @click="onSubmit"
          >
            登 录
          </el-button>
        </el-form>

        <div class="demo-tip" @click="fillDemo">
          <el-icon><InfoFilled /></el-icon>
          <span>演示账号 admin / Admin@123（点击填充）</span>
        </div>
      </div>

      <div class="panel-foot">体检康体检管理系统 · 本机演示环境</div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock, Plus, Check, InfoFilled } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref()
const loading = ref(false)
const form = reactive({ username: 'admin', password: '' })
const rules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function fillDemo() {
  form.username = 'admin'
  form.password = 'Admin@123'
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      await auth.login(form.username.trim(), form.password)
      ElMessage.success('登录成功')
      const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/dashboard'
      router.replace(redirect)
    } catch (e) {
      // 错误提示已由 axios 响应拦截器统一弹出
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.login-page {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: #f5f1e8;
}

/* 左侧品牌区 */
.login-hero {
  position: relative;
  flex: 1.15;
  display: flex;
  align-items: center;
  padding: 64px;
  overflow: hidden;
  color: #f3ead6;
  background: linear-gradient(150deg, #173a2f 0%, #102a22 55%, #0b201a 100%);
}
.hero-glow {
  position: absolute;
  width: 560px;
  height: 560px;
  right: -180px;
  top: -160px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(184, 153, 90, 0.22) 0%, rgba(184, 153, 90, 0) 68%);
}
.hero-ring {
  position: absolute;
  border-radius: 50%;
  border: 1px solid rgba(184, 153, 90, 0.22);
}
.hero-ring-1 { width: 420px; height: 420px; right: -120px; bottom: -140px; }
.hero-ring-2 { width: 260px; height: 260px; right: 40px; bottom: 30px; border-color: rgba(184, 153, 90, 0.14); }

.hero-inner { position: relative; z-index: 2; max-width: 470px; }
.hero-brand { display: flex; align-items: center; gap: 14px; margin-bottom: 52px; }
.hero-mark {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  color: #fff;
  background: linear-gradient(135deg, #c9a866, #9a7d42);
  box-shadow: 0 10px 24px rgba(184, 153, 90, 0.4);
}
.hero-name { font-size: 27px; font-weight: 700; letter-spacing: 5px; color: #f6efdd; }
.hero-sub { font-size: 11px; letter-spacing: 2px; color: rgba(243, 234, 214, 0.58); margin-top: 3px; }

.hero-title {
  font-size: 38px;
  line-height: 1.45;
  font-weight: 700;
  margin: 0 0 20px;
  color: #f7f0de;
  letter-spacing: 2px;
}
.hero-desc { font-size: 14px; line-height: 1.95; color: rgba(243, 234, 214, 0.78); margin: 0 0 30px; }

.hero-features { list-style: none; padding: 0; margin: 0 0 48px; }
.hero-features li {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 15px 0;
  font-size: 14px;
  color: rgba(243, 234, 214, 0.88);
}
.hero-features .el-icon { color: #d8bd7e; font-size: 16px; }
.hero-footer { font-size: 12px; color: rgba(243, 234, 214, 0.42); letter-spacing: 1px; }

/* 右侧表单区 */
.login-panel {
  width: 470px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
  background: linear-gradient(180deg, #fbf8f1 0%, #f0eadc 100%);
}
.login-card {
  width: 360px;
  padding: 42px 36px 30px;
  background: rgba(255, 253, 248, 0.92);
  border: 1px solid #e7e0d1;
  border-radius: 18px;
  box-shadow: 0 24px 60px rgba(20, 53, 43, 0.12);
}
.card-head { margin-bottom: 26px; }
.card-title { font-size: 24px; font-weight: 700; color: #14352b; letter-spacing: 2px; }
.card-sub { font-size: 13px; color: #6f7a73; margin-top: 8px; }

.login-card :deep(.el-input__wrapper) { border-radius: 10px; padding: 4px 14px; }
.login-card :deep(.el-input__inner) { height: 40px; }
.login-btn {
  width: 100%;
  height: 45px;
  margin-top: 8px;
  font-size: 15px;
  letter-spacing: 8px;
  border: none;
  border-radius: 10px;
  background: linear-gradient(135deg, #1e4d3f, #14352b);
  box-shadow: 0 10px 22px rgba(30, 77, 63, 0.28);
}
.login-btn:hover { background: linear-gradient(135deg, #2f6b57, #1e4d3f); }

.demo-tip {
  margin-top: 18px;
  padding: 9px 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 12px;
  color: #8a7d69;
  border-radius: 8px;
  cursor: pointer;
  transition: background .2s;
}
.demo-tip:hover { background: #f3efe4; color: #9a7d42; }

.panel-foot { position: absolute; bottom: 22px; font-size: 12px; color: #a99f8c; letter-spacing: 1px; }

@media (max-width: 920px) {
  .login-hero { display: none; }
  .login-panel { width: 100%; }
}
</style>
