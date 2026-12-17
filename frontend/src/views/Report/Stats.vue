<template>
  <div class="stats-page">
    <!-- 筛选条件 -->
    <div class="k-card filter-card">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="登记日期">
          <el-date-picker
            v-model="dateRange" type="daterange" value-format="YYYY-MM-DD"
            range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期"
            style="width: 240px"
          />
        </el-form-item>
        <el-form-item label="行业">
          <el-select v-model="filters.industry_code" placeholder="全部行业" clearable filterable style="width: 150px">
            <el-option v-for="i in industries" :key="i.industry_code" :label="i.industry_name" :value="i.industry_code" />
          </el-select>
        </el-form-item>
        <el-form-item label="区域">
          <el-select v-model="filters.region_code" placeholder="全部区域" clearable filterable style="width: 140px">
            <el-option v-for="r in regions" :key="r.region_code" :label="r.region_name" :value="r.region_code" />
          </el-select>
        </el-form-item>
        <el-form-item label="工种">
          <el-select v-model="filters.job_code" placeholder="全部工种" clearable filterable style="width: 140px">
            <el-option v-for="j in jobs" :key="j.job_code" :label="j.job_name" :value="j.job_code" />
          </el-select>
        </el-form-item>
        <el-form-item label="体检类型">
          <el-select v-model="filters.exam_type" placeholder="全部类型" clearable style="width: 160px">
            <el-option v-for="t in examTypeOptions" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部状态" clearable filterable style="width: 150px">
            <el-option v-for="s in statusOptions" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="reloadAll">查询</el-button>
          <el-button :icon="RefreshLeft" @click="resetFilters">重置</el-button>
          <el-button :icon="Download" @click="exportCurrent">导出 CSV</el-button>
        </el-form-item>
      </el-form>
    </div>

    <div class="k-card tabs-card">
      <el-tabs v-model="activeTab">
        <!-- 综合概览 -->
        <el-tab-pane label="综合概览" name="overview">
          <div class="kpi-grid">
            <div v-for="k in kpis" :key="k.label" class="kpi-card">
              <div class="kpi-icon" :style="{ background: k.bg, color: k.color }">
                <el-icon :size="20"><component :is="k.icon" /></el-icon>
              </div>
              <div class="kpi-label">{{ k.label }}</div>
              <div class="kpi-value num" :style="{ color: k.color }">{{ k.value }}</div>
            </div>
          </div>

          <el-row :gutter="16" class="chart-row">
            <el-col :xs="24" :lg="8">
              <div class="chart-card">
                <div class="k-card-header"><span class="k-card-title">登记状态分布</span></div>
                <div ref="statusRef" class="chart"></div>
              </div>
            </el-col>
            <el-col :xs="24" :lg="8">
              <div class="chart-card">
                <div class="k-card-header"><span class="k-card-title">体检类型分布</span></div>
                <div ref="examTypeRef" class="chart"></div>
              </div>
            </el-col>
            <el-col :xs="24" :lg="8">
              <div class="chart-card">
                <div class="k-card-header"><span class="k-card-title">行业分布</span></div>
                <div ref="industryRef" class="chart"></div>
              </div>
            </el-col>
          </el-row>
          <el-row :gutter="16" class="chart-row">
            <el-col :xs="24" :lg="8">
              <div class="chart-card">
                <div class="k-card-header"><span class="k-card-title">行政区域分布</span></div>
                <div ref="regionRef" class="chart"></div>
              </div>
            </el-col>
            <el-col :xs="24" :lg="8">
              <div class="chart-card">
                <div class="k-card-header"><span class="k-card-title">工种分布</span></div>
                <div ref="jobRef" class="chart"></div>
              </div>
            </el-col>
            <el-col :xs="24" :lg="8">
              <div class="chart-card">
                <div class="k-card-header"><span class="k-card-title">科室检查量（已检医嘱）</span></div>
                <div ref="deptRef" class="chart"></div>
              </div>
            </el-col>
          </el-row>
        </el-tab-pane>

        <!-- 工作量统计 -->
        <el-tab-pane label="工作量统计" name="workload">
          <div class="section-title">人员工作量（按登记单各环节操作人汇总）</div>
          <el-table :data="workload.list" stripe border size="default" style="width: 100%" class="table-card">
            <el-table-column type="index" label="#" width="50" align="center" />
            <el-table-column label="姓名" prop="real_name" width="110">
              <template #default="{ row }">{{ row.real_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="账号" prop="username" width="110" />
            <el-table-column label="科室" prop="dept_name" width="120">
              <template #default="{ row }">{{ row.dept_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="登记" prop="register_count" width="80" align="center" />
            <el-table-column label="收费" prop="charge_count" width="80" align="center" />
            <el-table-column label="检查条数" prop="exam_count" width="90" align="center" />
            <el-table-column label="检查人数" prop="exam_reg_count" width="90" align="center" />
            <el-table-column label="审核" prop="audit_count" width="80" align="center" />
            <el-table-column label="出具报告" prop="report_count" width="90" align="center" />
            <el-table-column label="合计" prop="total" width="90" align="center">
              <template #default="{ row }"><b class="num" style="color: var(--c-primary)">{{ row.total }}</b></template>
            </el-table-column>
          </el-table>

          <div class="section-title" style="margin-top: 22px">科室工作量（按检查结果归属科室）</div>
          <el-table :data="workload.dept_workload" stripe border size="default" style="width: 100%">
            <el-table-column type="index" label="#" width="50" align="center" />
            <el-table-column label="科室" prop="dept_name" min-width="160" />
            <el-table-column label="检查结果数" prop="result_count" width="120" align="center" />
            <el-table-column label="检查人数" prop="reg_count" width="120" align="center" />
            <el-table-column label="异常结果数" prop="abnormal_count" width="120" align="center">
              <template #default="{ row }">
                <span :style="{ color: row.abnormal_count > 0 ? '#c0392b' : 'inherit', fontWeight: row.abnormal_count > 0 ? 600 : 400 }">{{ row.abnormal_count }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 到检统计 -->
        <el-tab-pane label="到检统计" name="arrival">
          <div class="arrival-toolbar">
            <el-radio-group v-model="arrivalGroupBy" @change="loadArrival">
              <el-radio-button value="industry">按行业</el-radio-button>
              <el-radio-button value="region">按区域</el-radio-button>
              <el-radio-button value="job">按工种</el-radio-button>
              <el-radio-button value="status">按状态</el-radio-button>
            </el-radio-group>
            <span class="unit-tip">到检率 = 已到检 / 登记人数；报告合格率 = 合格报告 / 已出报告</span>
          </div>
          <el-table :data="arrival.list" stripe border size="default" style="width: 100%">
            <el-table-column type="index" label="#" width="50" align="center" />
            <el-table-column label="维度" min-width="160">
              <template #default="{ row }">{{ row.dim_name || row.dim_code || '未填写' }}</template>
            </el-table-column>
            <el-table-column label="登记人数" prop="reg_count" width="100" align="center" />
            <el-table-column label="已收费" prop="charged_count" width="90" align="center" />
            <el-table-column label="已到检" prop="examined_count" width="90" align="center" />
            <el-table-column label="已出报告" prop="reported_count" width="100" align="center" />
            <el-table-column label="合格" prop="pass_count" width="80" align="center">
              <template #default="{ row }"><span style="color: #2f6b57; font-weight: 600">{{ row.pass_count }}</span></template>
            </el-table-column>
            <el-table-column label="不合格" prop="fail_count" width="80" align="center">
              <template #default="{ row }"><span :style="{ color: row.fail_count > 0 ? '#c0392b' : 'inherit' }">{{ row.fail_count }}</span></template>
            </el-table-column>
            <el-table-column label="到检率" width="100" align="right">
              <template #default="{ row }">{{ pct(row.examined_count, row.reg_count) }}</template>
            </el-table-column>
            <el-table-column label="报告合格率" width="110" align="right">
              <template #default="{ row }">{{ pct(row.pass_count, row.reported_count) }}</template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import {
  Search, RefreshLeft, Download, Document, Wallet, UserFilled, DocumentChecked,
  CircleCheck, CircleClose, Money, Warning,
} from '@element-plus/icons-vue'
import { statsApi } from '../../api/stats'
import { industriesApi, regionsApi, jobsApi } from '../../api/baseData'

const STATUS_TEXT = {
  REGISTERED: '已登记', CHARGED: '已收费', ASSIGNED: '已分检', EXAMINING: '检查中',
  PENDING_AUDIT: '待总检', AUDITED: '已审核', REPORTED: '已出报告', CERTIFIED: '已发证',
  RECHECK: '复查', TRANSFER: '调离', CLOSED: '已关闭',
}
const EXAM_TYPE_TEXT = {
  GENERAL: '普通体检', PRACTITIONER: '从业人员健康检查', OCCUPATIONAL: '职业健康检查', INDUSTRY: '工矿体检',
}
const statusOptions = Object.entries(STATUS_TEXT).map(([value, label]) => ({ value, label }))
const examTypeOptions = Object.entries(EXAM_TYPE_TEXT).map(([value, label]) => ({ value, label }))

const route = useRoute()
const activeTab = ref(route.query.tab || 'overview')
const dateRange = ref([])
const filters = reactive({ industry_code: '', region_code: '', job_code: '', exam_type: '', status: '' })

const industries = ref([])
const regions = ref([])
const jobs = ref([])

const overview = ref({ cards: {}, status_dist: [], exam_type_dist: [], industry_dist: [], region_dist: [], job_dist: [], dept_dist: [] })
const workload = ref({ list: [], dept_workload: [] })
const arrival = ref({ group_by: 'industry', list: [] })
const arrivalGroupBy = ref('industry')

const statusRef = ref(null)
const examTypeRef = ref(null)
const industryRef = ref(null)
const regionRef = ref(null)
const jobRef = ref(null)
const deptRef = ref(null)
const chartInstances = {}

const PALETTE = ['#1e4d3f', '#2f6b57', '#b8995a', '#7a8a82', '#8a6d3b', '#5b8a72', '#c9a86a', '#9aa39c']

const kpis = computed(() => {
  const c = overview.value.cards || {}
  return [
    { label: '登记总数', value: c.reg_count ?? 0, icon: Document, color: '#1e4d3f', bg: 'rgba(30,77,63,0.10)' },
    { label: '已收费', value: c.charged_count ?? 0, icon: Wallet, color: '#8a6d3b', bg: 'rgba(184,153,90,0.16)' },
    { label: '已检人数', value: c.examined_count ?? 0, icon: UserFilled, color: '#2f6b57', bg: 'rgba(47,107,87,0.10)' },
    { label: '已出报告', value: c.reported_count ?? 0, icon: DocumentChecked, color: '#1e4d3f', bg: 'rgba(30,77,63,0.10)' },
    { label: '合格报告', value: c.pass_count ?? 0, icon: CircleCheck, color: '#2f6b57', bg: 'rgba(47,107,87,0.10)' },
    { label: '不合格报告', value: c.fail_count ?? 0, icon: CircleClose, color: '#c0392b', bg: 'rgba(192,57,43,0.10)' },
    { label: '收费总额(元)', value: fmtMoney(c.charge_total), icon: Money, color: '#8a6d3b', bg: 'rgba(184,153,90,0.16)' },
    { label: '异常结果', value: c.abnormal_count ?? 0, icon: Warning, color: '#d9822b', bg: 'rgba(217,130,43,0.12)' },
  ]
})

function fmtMoney(v) {
  return Number(v || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
function pct(a, b) {
  a = Number(a || 0); b = Number(b || 0)
  return b > 0 ? `${((a / b) * 100).toFixed(1)}%` : '—'
}

function buildParams() {
  const p = {}
  if (dateRange.value && dateRange.value.length === 2) {
    p.date_from = dateRange.value[0]
    p.date_to = dateRange.value[1]
  }
  Object.entries(filters).forEach(([k, v]) => { if (v) p[k] = v })
  return p
}

async function loadOptions() {
  const pick = async (api) => {
    try {
      const res = await api.list({ page_size: 1000 })
      return res?.items || res?.list || res?.records || (Array.isArray(res) ? res : [])
    } catch { return [] }
  }
  const [ind, reg, job] = await Promise.all([pick(industriesApi), pick(regionsApi), pick(jobsApi)])
  industries.value = ind
  regions.value = reg
  jobs.value = job
}

async function loadOverview() {
  try {
    overview.value = await statsApi.overview(buildParams())
    await nextTick()
    renderCharts()
  } catch { /* 拦截器已提示 */ }
}
async function loadWorkload() {
  try { workload.value = await statsApi.workload(buildParams()) } catch { /* ignore */ }
}
async function loadArrival() {
  try { arrival.value = await statsApi.arrival({ ...buildParams(), group_by: arrivalGroupBy.value }) } catch { /* ignore */ }
}
function reloadAll() {
  loadOverview()
  loadWorkload()
  loadArrival()
}
function resetFilters() {
  dateRange.value = []
  Object.keys(filters).forEach((k) => { filters[k] = '' })
  arrivalGroupBy.value = 'industry'
  reloadAll()
}

function pieOption(data) {
  return {
    color: PALETTE,
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, icon: 'circle', textStyle: { color: '#6f7a73', fontSize: 12 }, type: 'scroll' },
    series: [{
      type: 'pie', radius: ['42%', '68%'], center: ['50%', '44%'], avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 2 },
      label: { color: '#44504a', fontSize: 12 },
      data: (data || []).map((d) => ({ name: d.name || d.code || '未知', value: Number(d.count) || 0 })),
    }],
  }
}
function barOption(data, horizontal = false) {
  const names = (data || []).map((d) => d.name || d.code || '未知')
  const vals = (data || []).map((d) => Number(d.count ?? d.done_count ?? 0) || 0)
  return {
    grid: { left: horizontal ? 76 : 44, right: 24, top: 28, bottom: horizontal ? 24 : 58 },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: horizontal
      ? { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#efe9db' } }, axisLabel: { color: '#9aa39c' } }
      : { type: 'category', data: names, axisTick: { show: false }, axisLine: { lineStyle: { color: '#d8d0bf' } }, axisLabel: { color: '#6f7a73', interval: 0, rotate: names.length > 5 ? 28 : 0 } },
    yAxis: horizontal
      ? { type: 'category', data: names, axisTick: { show: false }, axisLine: { lineStyle: { color: '#d8d0bf' } }, axisLabel: { color: '#6f7a73' } }
      : { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#efe9db' } }, axisLabel: { color: '#9aa39c' } },
    series: [{
      type: 'bar', data: vals, barMaxWidth: 32,
      itemStyle: { borderRadius: horizontal ? [0, 6, 6, 0] : [6, 6, 0, 0], color: new echarts.graphic.LinearGradient(0, 0, horizontal ? 1 : 0, horizontal ? 0 : 1, [{ offset: 0, color: '#2f6b57' }, { offset: 1, color: '#1e4d3f' }]) },
      label: { show: true, position: horizontal ? 'right' : 'top', color: '#1e4d3f', fontSize: 11 },
    }],
  }
}
function renderChart(key, el, option) {
  if (!el) return
  if (!chartInstances[key]) chartInstances[key] = echarts.init(el)
  chartInstances[key].setOption(option, true)
}
function renderCharts() {
  const o = overview.value
  const statusData = (o.status_dist || []).map((d) => ({ ...d, name: STATUS_TEXT[d.code] || d.code }))
  const typeData = (o.exam_type_dist || []).map((d) => ({ ...d, name: EXAM_TYPE_TEXT[d.code] || d.code }))
  renderChart('status', statusRef.value, pieOption(statusData))
  renderChart('examType', examTypeRef.value, pieOption(typeData))
  renderChart('industry', industryRef.value, barOption(o.industry_dist, true))
  renderChart('region', regionRef.value, barOption(o.region_dist))
  renderChart('job', jobRef.value, barOption(o.job_dist))
  renderChart('dept', deptRef.value, barOption(o.dept_dist, true))
}
function resizeCharts() { Object.values(chartInstances).forEach((c) => c.resize()) }

function exportCsv(filename, columns, rows) {
  const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const header = columns.map((c) => esc(c.label)).join(',')
  const lines = rows.map((r) => columns.map((c) => esc(r[c.prop])).join(','))
  const csv = '﻿' + [header, ...lines].join('\r\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
function exportCurrent() {
  const stamp = new Date().toISOString().slice(0, 10)
  if (activeTab.value === 'workload') {
    exportCsv(`工作量统计_${stamp}.csv`, [
      { label: '姓名', prop: 'real_name' }, { label: '账号', prop: 'username' }, { label: '科室', prop: 'dept_name' },
      { label: '登记', prop: 'register_count' }, { label: '收费', prop: 'charge_count' }, { label: '检查条数', prop: 'exam_count' },
      { label: '检查人数', prop: 'exam_reg_count' }, { label: '审核', prop: 'audit_count' }, { label: '出具报告', prop: 'report_count' }, { label: '合计', prop: 'total' },
    ], workload.value.list)
  } else if (activeTab.value === 'arrival') {
    exportCsv(`到检统计_${stamp}.csv`, [
      { label: '维度', prop: 'dim_name' }, { label: '登记人数', prop: 'reg_count' }, { label: '已收费', prop: 'charged_count' },
      { label: '已到检', prop: 'examined_count' }, { label: '已出报告', prop: 'reported_count' }, { label: '合格', prop: 'pass_count' }, { label: '不合格', prop: 'fail_count' },
    ], arrival.value.list)
  } else {
    const rows = (overview.value.status_dist || []).map((d) => ({ status: STATUS_TEXT[d.code] || d.code, count: d.count }))
    exportCsv(`登记状态分布_${stamp}.csv`, [{ label: '状态', prop: 'status' }, { label: '数量', prop: 'count' }], rows)
  }
  ElMessage.success('已导出 CSV')
}

onMounted(async () => {
  await loadOptions()
  await reloadAll()
  window.addEventListener('resize', resizeCharts)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  Object.values(chartInstances).forEach((c) => c.dispose())
})
</script>

<style scoped>
.stats-page { display: flex; flex-direction: column; gap: 14px; }
.filter-card { padding: 14px 16px 2px; }
.filter-form :deep(.el-form-item) { margin-bottom: 12px; }
.tabs-card { padding: 6px 18px 18px; }
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin: 6px 0 18px; }
.kpi-card { position: relative; padding: 14px 16px; border-radius: 14px; background: linear-gradient(135deg, #fbf9f4, #f4efe4); border: 1px solid #ece5d5; overflow: hidden; }
.kpi-label { color: var(--c-muted); font-size: 13px; margin-bottom: 8px; }
.kpi-value { font-size: 24px; font-weight: 700; line-height: 1.1; }
.kpi-icon { position: absolute; right: 14px; top: 14px; width: 38px; height: 38px; border-radius: 10px; display: flex; align-items: center; justify-content: center; }
.chart-row { margin-bottom: 16px; }
.chart-card { padding: 14px 16px 6px; }
.chart-card .k-card-header { margin-bottom: 4px; }
.chart { height: 280px; width: 100%; }
.section-title { font-size: 15px; font-weight: 600; color: var(--c-primary-deep); margin: 6px 0 12px; padding-left: 10px; border-left: 3px solid var(--c-primary); }
.table-card { margin-bottom: 8px; }
.arrival-toolbar { display: flex; justify-content: space-between; align-items: center; margin: 4px 0 14px; flex-wrap: wrap; gap: 10px; }
.unit-tip { color: var(--c-muted); font-size: 12px; }
</style>
