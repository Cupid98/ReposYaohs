<template>
  <div class="placeholder k-card">
    <div class="ph-icon"><el-icon :size="40"><Files /></el-icon></div>
    <h2 class="font-serif">{{ route.meta.title || '模块' }}</h2>
    <p class="ph-desc">该模块属于体检业务二期规划，当前首期已交付：<b>工作台、数字字典、疾病编码</b>。</p>
    <el-button type="primary" @click="router.push('/dashboard')">返回工作台</el-button>
  </div>
</template>

<script setup>
import { useRoute, useRouter } from 'vue-router'
const route = useRoute()
const router = useRouter()
</script>

<style scoped>
.placeholder {
  min-height: 420px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 14px; text-align: center; padding: 40px;
}
.ph-icon {
  width: 84px; height: 84px; border-radius: 24px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, rgba(30,77,63,0.1), rgba(184,153,90,0.14));
  color: var(--c-primary);
  margin-bottom: 6px;
}
.placeholder h2 { margin: 0; color: var(--c-primary-deep); font-size: 24px; letter-spacing: 2px; }
.ph-desc { color: var(--c-muted); max-width: 520px; line-height: 1.9; margin: 0 0 10px; }
</style>
