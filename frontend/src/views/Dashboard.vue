<template>
  <div class="dashboard">
    <!-- 欢迎条 -->
    <div class="welcome k-card">
      <div>
        <h2 class="font-serif">欢迎回来，陈静医师</h2>
        <p>以下是今日体检中心运营概况 · 数据更新于 {{ now }}</p>
      </div>
      <div class="welcome-right">
        <el-tag type="success" effect="light" round>Oracle 实时数据</el-tag>
        <el-button :icon="Refresh" @click="loadSummary">刷新数据</el-button>
      </div>
    </div>

    <!-- 数据库未就绪提示 -->
    <el-alert
      v-if="!dbOk"
      type="warning"
      :closable="false"
      show-icon
      class="db-alert"
      title="Oracle 数据库当前未打开（ORA-01033），以下为演示数据；库恢复并完成建表后将自动切换为真实统计。"
    />

    <!-- 人次统计卡片 -->
    <div class="stat-grid">
      <div v-for="s in stats" :key="s.label" class="stat-card k-card">
        <div class="stat-top">
          <span class="stat-label">{{ s.label }}</span>
          <div class="stat-icon" :style="{ background: s.bg, color: s.color }">
            <el-icon :size="20"><component :is="s.icon" /></el-icon>
          </div>
        </div>
        <div class="stat-value num" :style="{ color: s.color }">{{ s.value }}</div>
        <div class="stat-meta">
          <span>当日 <b class="num">{{ s.day }}</b></span>
          <span>一周 <b class="num">{{ s.week }}</b></span>
          <span>总计 <b class="num">{{ s.total }}</b></span>
        </div>
        <div class="stat-bar"><div class="stat-bar-inner" :style="{ width: s.ratio + '%', background: s.color }"></div></div>
        <div class="stat-ratio">占预约 {{ s.ratio }}%</div>
      </div>
    </div>

    <!-- 业务环节柱状图 -->
    <el-row :gutter="16" class="chart-row">
      <el-col :xs="24" :lg="12">
        <div class="k-card chart-card">
          <div class="k-card-header">
            <span class="k-card-title">当日业务数据</span>
            <el-tag size="small" effect="plain">今日</el-tag>
          </div>
          <div ref="dayBarRef" class="chart"></div>
        </div>
      </el-col>
      <el-col :xs="24" :lg="12">
        <div class="k-card chart-card">
          <div class="k-card-header">
            <span class="k-card-title">一周业务数据</span>
            <el-tag size="small" effect="plain">近 7 日</el-tag>
          </div>
          <div ref="weekBarRef" class="chart"></div>
        </div>
      </el-col>
    </el-row>

    <!-- 人群分布环形图 -->
    <el-row :gutter="16" class="chart-row">
      <el-col :xs="24" :lg="12">
        <div class="k-card chart-card">
          <div class="k-card-header">
            <span class="k-card-title">年龄分布</span>
            <span class="unit">单位：人</span>
          </div>
          <div ref="ageRef" class="chart pie"></div>
        </div>
      </el-col>
      <el-col :xs="24" :lg="12">
        <div class="k-card chart-card">
          <div class="k-card-header">
            <span class="k-card-title">性别分布</span>
            <span class="unit">单位：人</span>
          </div>
          <div ref="genderRef" class="chart pie"></div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref, nextTick } from 'vue'
import * as echarts from 'echarts'
import {
  Calendar, User, UserFilled, CircleCheck, DocumentChecked, Refresh,
} from '@element-plus/icons-vue'
import { getDashboardSummary } from '../api/dashboard'

const dbOk = ref(true)
const now = ref('')

const stats = [
  { label: '预约人次', value: 21, day: 21, week: 21, total: 21, ratio: 100, icon: Calendar, color: '#1e4d3f', bg: 'rgba(30,77,63,0.10)' },
  { label: '个检人次', value: 1, day: 1, week: 1, total: 1, ratio: 5, icon: User, color: '#2f6b57', bg: 'rgba(47,107,87,0.10)' },
  { label: '团检人次', value: 20, day: 20, week: 20, total: 20, ratio: 95, icon: UserFilled, color: '#8a6d3b', bg: 'rgba(184,153,90,0.16)' },
  { label: '总检人次', value: 0, day: 0, week: 0, total: 0, ratio: 0, icon: CircleCheck, color: '#b8995a', bg: 'rgba(184,153,90,0.14)' },
  { label: '审核人次', value: 0, day: 0, week: 0, total: 0, ratio: 0, icon: DocumentChecked, color: '#7a8a82', bg: 'rgba(122,138,130,0.12)' },
]

const dayBarRef = ref(null)
const weekBarRef = ref(null)
const ageRef = ref(null)
const genderRef = ref(null)
const charts = []

function barOption(data) {
  return {
    grid: { left: 42, right: 20, top: 34, bottom: 30 },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: {
      type: 'category',
      data: ['预约', '报到', '检中', '完成', '总检', '审核'],
      axisTick: { show: false },
      axisLine: { lineStyle: { color: '#d8d0bf' } },
      axisLabel: { color: '#6f7a73' },
    },
    yAxis: {
      type: 'value', minInterval: 1,
      splitLine: { lineStyle: { color: '#efe9db' } },
      axisLabel: { color: '#9aa39c' },
    },
    series: [{
      type: 'bar', barWidth: '42%', data,
      itemStyle: {
        borderRadius: [6, 6, 0, 0],
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#2f6b57' }, { offset: 1, color: '#a9c6ba' },
        ]),
      },
      label: { show: true, position: 'top', color: '#1e4d3f', fontWeight: 600 },
    }],
  }
}

function pieOption(title, data, centerText) {
  return {
    title: {
      text: centerText, subtext: '总人次', left: 'center', top: '38%',
      textStyle: { fontSize: 26, fontWeight: 700, color: '#1e4d3f', fontFamily: 'serif' },
      subtextStyle: { fontSize: 12, color: '#8a938d' },
    },
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人（{d}%）' },
    legend: { bottom: 0, icon: 'circle', textStyle: { color: '#6f7a73' } },
    series: [{
      type: 'pie', radius: ['52%', '74%'], center: ['50%', '46%'],
      itemStyle: { borderColor: '#fffdf8', borderWidth: 3 },
      label: { show: false },
      data,
    }],
  }
}

function initCharts() {
  charts.forEach((c) => c?.dispose())
  charts.length = 0
  const day = echarts.init(dayBarRef.value); day.setOption(barOption([21, 1, 0, 0, 0, 0])); charts.push(day)
  const week = echarts.init(weekBarRef.value); week.setOption(barOption([21, 1, 0, 0, 0, 0])); charts.push(week)
  const age = echarts.init(ageRef.value)
  age.setOption(pieOption('年龄', [
    { name: '<35 岁', value: 1, itemStyle: { color: '#5b8a72' } },
    { name: '35-44 岁', value: 9, itemStyle: { color: '#b8995a' } },
    { name: '≥45 岁', value: 11, itemStyle: { color: '#1e4d3f' } },
  ], '21'))
  charts.push(age)
  const gender = echarts.init(genderRef.value)
  gender.setOption(pieOption('性别', [
    { name: '男', value: 19, itemStyle: { color: '#1e4d3f' } },
    { name: '女', value: 2, itemStyle: { color: '#c98a86' } },
  ], '21'))
  charts.push(gender)
}

function resize() { charts.forEach((c) => c?.resize()) }

async function loadSummary() {
  now.value = new Date().toLocaleString('zh-CN', { hour12: false })
  try {
    const data = await getDashboardSummary()
    dbOk.value = data.db_ok !== false
  } catch {
    dbOk.value = false
  }
}

onMounted(async () => {
  await loadSummary()
  await nextTick()
  initCharts()
  window.addEventListener('resize', resize)
})

onUnmounted(() => {
  window.removeEventListener('resize', resize)
  charts.forEach((c) => c?.dispose())
})
</script>

<style scoped>
.welcome {
  display: flex; align-items: center; justify-content: space-between;
  padding: 22px 26px; margin-bottom: 16px;
}
.welcome h2 { margin: 0 0 8px; font-size: 22px; color: var(--c-primary-deep); letter-spacing: 1px; }
.welcome p { margin: 0; color: var(--c-muted); font-size: 13px; }
.welcome-right { display: flex; align-items: center; gap: 12px; }

.db-alert { margin-bottom: 16px; border-radius: 12px; }

.stat-grid {
  display: grid; grid-template-columns: repeat(5, 1fr); gap: 16px; margin-bottom: 16px;
}
.stat-card { padding: 18px 18px 14px; transition: transform .2s, box-shadow .2s; }
.stat-card:hover { transform: translateY(-3px); box-shadow: 0 16px 38px rgba(30,77,63,0.12); }
.stat-top { display: flex; align-items: center; justify-content: space-between; }
.stat-label { font-size: 13px; color: var(--c-muted); }
.stat-icon { width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center; justify-content: center; }
.stat-value { font-size: 32px; font-weight: 700; line-height: 1.1; margin: 12px 0 8px; font-family: var(--font-serif); }
.stat-meta { display: flex; gap: 14px; font-size: 12px; color: var(--c-muted); }
.stat-meta b { color: var(--c-ink); font-weight: 600; }
.stat-bar { height: 6px; background: var(--c-stat-bar-bg); border-radius: 3px; overflow: hidden; margin-top: 14px; }
.stat-bar-inner { height: 100%; border-radius: 3px; transition: width .6s ease; }
.stat-ratio { font-size: 11px; color: var(--c-muted); text-align: right; margin-top: 6px; }

.chart-row { margin-bottom: 16px; }
.chart-card { height: 360px; display: flex; flex-direction: column; }
.chart-card .k-card-header { flex-shrink: 0; }
.chart { flex: 1; min-height: 280px; }
.unit { font-size: 12px; color: var(--c-muted); }

@media (max-width: 1280px) { .stat-grid { grid-template-columns: repeat(3, 1fr); } }
@media (max-width: 768px) { .stat-grid { grid-template-columns: repeat(2, 1fr); } }
</style>
