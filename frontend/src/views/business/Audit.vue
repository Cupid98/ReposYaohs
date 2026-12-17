<template>
  <div class="audit-page">
    <div class="k-card table-card">
      <el-tabs v-model="activeTab" class="biz-tabs" @tab-change="onTabChange">
        <!-- 待总检审核 -->
        <el-tab-pane label="待总检审核" name="pending">
          <div class="toolbar">
            <el-input v-model="pendingKeyword" placeholder="登记号 / 姓名" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadPending" @clear="loadPending" />
            <el-button type="primary" :icon="Search" @click="loadPending">查询</el-button>
            <el-button :icon="Refresh" @click="loadPending">刷新</el-button>
            <span class="toolbar-tip">所有科室项目完成后进入待总检，由主检医师审核并出具结论</span>
          </div>
          <el-table :data="pendingList" v-loading="pendingLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column prop="gender" label="性别" width="64" align="center" />
            <el-table-column prop="exam_type_text" label="体检类型" width="140" />
            <el-table-column prop="package_name" label="套餐" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ row.package_name || '—' }}</template>
            </el-table-column>
            <el-table-column prop="unit_name" label="单位" min-width="130" show-overflow-tooltip>
              <template #default="{ row }">{{ row.unit_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="登记时间" width="158">
              <template #default="{ row }">{{ fmt(row.register_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="120" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" :icon="Check" @click="openAudit(row)">总检审核</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无待总检登记" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, prev, pager, next" :total="pendingTotal" :current-page="pendingPage" :page-size="pendingPageSize" @current-change="onPendingPage" />
          </div>
        </el-tab-pane>

        <!-- 报告管理 -->
        <el-tab-pane label="报告管理" name="reports">
          <div class="toolbar">
            <el-input v-model="reportQuery.keyword" placeholder="报告号 / 登记号 / 姓名" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadReports" @clear="loadReports" />
            <el-select v-model="reportQuery.overall_result" placeholder="总体结论" clearable class="filter-select" @change="loadReports">
              <el-option label="合格" value="PASS" />
              <el-option label="不合格" value="FAIL" />
              <el-option label="复查" value="RECHECK" />
              <el-option label="调离" value="TRANSFER" />
            </el-select>
            <el-select v-model="reportQuery.status" placeholder="报告状态" clearable class="filter-select" @change="loadReports">
              <el-option label="已审核" value="AUDITED" />
              <el-option label="已打印" value="PRINTED" />
              <el-option label="已领取" value="PICKED" />
            </el-select>
            <el-button type="primary" :icon="Search" @click="loadReports">查询</el-button>
            <el-button :icon="Refresh" @click="loadReports">刷新</el-button>
          </div>
          <el-table :data="reportList" v-loading="reportLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="report_no" label="报告编号" width="160" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column label="总体结论" width="100" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="overallTagType(row.overall_result)">{{ overallText(row.overall_result) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="报告状态" width="96" align="center">
              <template #default="{ row }">
                <el-tag size="small" effect="plain">{{ reportStatusText(row.report_status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="chief_doctor_name" label="主检医师" width="110" />
            <el-table-column label="审核时间" width="158">
              <template #default="{ row }">{{ fmt(row.audit_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="312" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" :icon="View" @click="openPreview(row)">预览</el-button>
                <el-tag v-if="markedRegIds.has(row.reg_id)" size="small" type="danger" effect="light">已标识</el-tag>
                <el-button v-else link type="warning" :icon="Warning" @click="openReportMark(row)">禁忌</el-button>
                <el-button v-if="row.reg_status === 'AUDITED'" link type="success" @click="issueReport(row)">出具报告</el-button>
                <el-button link type="warning" :icon="Printer" @click="printReport(row)">打印</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无报告，完成总检审核后生成" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, sizes, prev, pager, next" :total="reportTotal" :current-page="reportPage" :page-size="reportPageSize" :page-sizes="[10,20,50]" @current-change="onReportPage" @size-change="onReportSize" />
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 总检审核抽屉 -->
    <el-drawer v-model="auditVisible" title="总检审核" size="720px" destroy-on-close>
      <div v-if="auditDetail">
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="登记号">{{ auditDetail.reg_no }}</el-descriptions-item>
          <el-descriptions-item label="姓名">{{ auditDetail.person?.name }}</el-descriptions-item>
          <el-descriptions-item label="性别 / 年龄">{{ auditDetail.person?.gender }} / {{ ageOf(auditDetail.person?.birth_date) }}</el-descriptions-item>
          <el-descriptions-item label="身份证">{{ auditDetail.person?.id_card_no }}</el-descriptions-item>
          <el-descriptions-item label="单位">{{ auditDetail.unit_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="套餐">{{ auditDetail.package_id ? '#' + auditDetail.package_id : '—' }}</el-descriptions-item>
        </el-descriptions>

        <div class="audit-progress">
          科室项目完成情况：
          <el-tag size="small" :type="unfinishedCount === 0 ? 'success' : 'danger'">
            {{ (auditDetail.orders || []).filter((o) => o.status === 'DONE').length }} / {{ (auditDetail.orders || []).length }} 已完成
          </el-tag>
          <span v-if="unfinishedCount > 0" class="muted">尚有 {{ unfinishedCount }} 项未完成，不能审核</span>
        </div>

        <div class="form-section-title">各科室检查结果</div>
        <el-table :data="auditDetail.results || []" size="small" border max-height="300">
          <el-table-column prop="dept_name" label="科室" width="120" />
          <el-table-column prop="item_name" label="项目" min-width="140" />
          <el-table-column label="结果" min-width="130">
            <template #default="{ row }">{{ row.result_value || (row.result_num != null ? row.result_num + (row.unit || '') : '—') }}</template>
          </el-table-column>
          <el-table-column label="异常" width="70" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.is_abnormal" size="small" type="danger">异常</el-tag>
              <span v-else class="muted">正常</span>
            </template>
          </el-table-column>
          <el-table-column prop="conclusion_code" label="结论" width="100">
            <template #default="{ row }">{{ row.conclusion_code || '—' }}</template>
          </el-table-column>
        </el-table>

        <div class="form-section-title">科室检查小结（{{ auditSummaries.length }}）</div>
        <div v-if="auditSummaries.length" class="dept-summary-list">
          <div v-for="s in auditSummaries" :key="s.id" class="dept-summary-card">
            <div class="dept-summary-head">
              <span class="dept-summary-name">{{ s.dept_name || '科室' }}</span>
              <span class="muted">{{ s.doctor_name || '' }}<template v-if="s.updated_at"> · {{ fmt(s.updated_at) }}</template></span>
              <el-button link type="primary" size="small" class="merge-btn" @click="appendSummaryToOpinion(s)">并入主检意见</el-button>
            </div>
            <div class="dept-summary-body">{{ s.summary }}</div>
          </div>
        </div>
        <div v-else class="muted empty-summary">暂无科室小结；可在「科室检查」页按患者点「小结」保存。</div>

        <div class="form-section-title">主检结论</div>
        <el-form label-width="92px">
          <el-form-item label="总体结论">
            <el-radio-group v-model="auditForm.overall_result">
              <el-radio-button label="PASS">合格</el-radio-button>
              <el-radio-button label="FAIL">不合格</el-radio-button>
              <el-radio-button label="RECHECK">复查</el-radio-button>
              <el-radio-button label="TRANSFER">调离</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="主检医师意见">
            <div class="opinion-quick">
              <span class="quick-label">常用意见：</span>
              <el-tag
                v-for="(t, i) in opinionTemplates" :key="i" size="small" effect="plain"
                class="quick-tag" @click="appendOpinion(t.text)"
              >{{ t.label }}</el-tag>
            </div>
            <el-input v-model="auditForm.chief_opinion" type="textarea" :rows="4" placeholder="综合各科室结果填写主检意见、健康建议或复查/调离说明" />
          </el-form-item>
        </el-form>

        <div class="drawer-footer">
          <el-button type="warning" plain :icon="Warning" @click="openAuditMark">职业禁忌标识</el-button>
          <el-button @click="auditVisible = false">取消</el-button>
          <el-button type="primary" :loading="savingAudit" @click="submitAudit">提交审核</el-button>
        </div>
      </div>
    </el-drawer>

    <!-- 报告查看抽屉 -->
    <el-drawer v-model="reportVisible" title="体检报告" size="720px" destroy-on-close>
      <div v-if="reportDetail">
        <div class="report-head">
          <div class="report-brand">体检康 · 健康体检报告</div>
          <div class="report-no">报告编号：{{ reportDetail.report_no }}</div>
        </div>
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="姓名">{{ reportDetail.person_name }}</el-descriptions-item>
          <el-descriptions-item label="性别">{{ reportDetail.gender }}</el-descriptions-item>
          <el-descriptions-item label="身份证">{{ reportDetail.id_card_no }}</el-descriptions-item>
          <el-descriptions-item label="单位">{{ reportDetail.unit_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="总体结论">
            <el-tag size="small" :type="overallTagType(reportDetail.overall_result)">{{ overallText(reportDetail.overall_result) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="主检医师">{{ reportDetail.chief_doctor_name || '—' }}</el-descriptions-item>
        </el-descriptions>

        <div class="form-section-title">检查结果明细</div>
        <el-table :data="reportDetail.items || []" size="small" border>
          <el-table-column type="index" label="#" width="48" align="center" />
          <el-table-column prop="item_name" label="检查项目" min-width="160" />
          <el-table-column prop="result" label="结果" min-width="130" />
          <el-table-column prop="conclusion" label="结论" width="100">
            <template #default="{ row }">{{ row.conclusion || '—' }}</template>
          </el-table-column>
          <el-table-column label="异常" width="70" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.abnormal_flag" size="small" type="danger">异常</el-tag>
              <span v-else class="muted">正常</span>
            </template>
          </el-table-column>
        </el-table>

        <template v-if="reportDetail.exam_summaries && reportDetail.exam_summaries.length">
          <div class="form-section-title">科室检查小结</div>
          <div v-for="s in reportDetail.exam_summaries" :key="s.id" class="dept-summary-card">
            <div class="dept-summary-head">
              <span class="dept-summary-name">{{ s.dept_name || '科室' }}</span>
              <span class="muted">{{ s.doctor_name || '' }}<template v-if="s.updated_at"> · {{ fmt(s.updated_at) }}</template></span>
            </div>
            <div class="dept-summary-body">{{ s.summary }}</div>
          </div>
        </template>

        <div class="form-section-title">主检意见</div>
        <div class="opinion-box">{{ reportDetail.chief_opinion || '—' }}</div>

        <div class="drawer-footer">
          <el-button :icon="Printer" type="primary" @click="printReport(reportDetail)">打印报告</el-button>
        </div>
      </div>
    </el-drawer>

    <BlacklistMarkDialog
      v-model="markVisible"
      :reg-id="markRegId"
      :report-id="markReportId"
      :person="markPerson"
      source="REPORT"
      title="总检报告 · 职业禁忌标识"
      @success="onMarked"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, Printer, Refresh, Search, View, Warning } from '@element-plus/icons-vue'
import { blacklistApi, examApi, regApi, reportApi } from '../../api/biz'
import { opinionTemplatesApi } from '../../api/baseData'
import BlacklistMarkDialog from '../../components/BlacklistMarkDialog.vue'

const route = useRoute()
const router = useRouter()
const activeTab = ref('pending')

const pendingLoading = ref(false)
const pendingList = ref([])
const pendingTotal = ref(0)
const pendingPage = ref(1)
const pendingPageSize = ref(20)
const pendingKeyword = ref('')

const reportLoading = ref(false)
const reportList = ref([])
const reportTotal = ref(0)
const reportPage = ref(1)
const reportPageSize = ref(20)
const reportQuery = reactive({ keyword: '', overall_result: '', status: '' })

const auditVisible = ref(false)
const auditDetail = ref(null)
const savingAudit = ref(false)
const auditForm = reactive({ overall_result: 'PASS', chief_opinion: '' })
const auditSummaries = ref([])
const FALLBACK_OPINIONS = [
  { label: '未见异常·合格', text: '本次体检各项检查指标未见明显异常，符合从业人员健康检查要求，综合评定为合格。' },
  { label: '检验正常', text: '血常规、肝功能等实验室检查结果均在参考范围内，未见明显异常。' },
  { label: '胸片正常', text: '胸部 X 线检查未见明显活动性病变。' },
  { label: '健康建议', text: '建议保持规律作息与均衡饮食，适当运动，定期进行健康体检。' },
  { label: '建议复查', text: '部分检查指标异常，建议复查后再行综合结论。' },
  { label: '职业禁忌·调离', text: '发现职业禁忌相关情况，建议调离接触直接入口食品的岗位，并按规定复查。' },
]
const opinionTemplates = ref(FALLBACK_OPINIONS)
async function loadOpinionTemplates() {
  try {
    const res = await opinionTemplatesApi.list({ page: 1, page_size: 200 })
    const list = (res.list || []).filter((t) => t.status === 1)
    if (list.length) opinionTemplates.value = list.map((t) => ({ label: t.template_name, text: t.content }))
  } catch (e) { /* 接口不可用时使用内置兜底 */ }
}
function appendOpinion(text) {
  const cur = (auditForm.chief_opinion || '').trim()
  auditForm.chief_opinion = cur ? `${cur}\n${text}` : text
}
function appendSummaryToOpinion(s) {
  const text = `【${s.dept_name || '科室'}小结】\n${s.summary || ''}`
  appendOpinion(text)
  ElMessage.success('已并入主检意见，可继续编辑')
}
const unfinishedCount = computed(() => (auditDetail.value?.orders || []).filter((o) => o.status !== 'DONE').length)

const reportVisible = ref(false)
const reportDetail = ref(null)

function fmt(v) { return v ? String(v).replace('T', ' ').slice(0, 16) : '—' }
function overallText(s) { return { PASS: '合格', FAIL: '不合格', RECHECK: '复查', TRANSFER: '调离' }[s] || s || '—' }
function overallTagType(s) { return { PASS: 'success', FAIL: 'danger', RECHECK: 'warning', TRANSFER: 'warning' }[s] || 'info' }
function reportStatusText(s) { return { DRAFT: '草稿', AUDITED: '已审核', PRINTED: '已打印', PICKED: '已领取' }[s] || s || '—' }
function ageOf(birth) {
  if (!birth) return '—'
  const b = new Date(String(birth).slice(0, 10))
  if (isNaN(b)) return '—'
  const now = new Date()
  let age = now.getFullYear() - b.getFullYear()
  const m = now.getMonth() - b.getMonth()
  if (m < 0 || (m === 0 && now.getDate() < b.getDate())) age -= 1
  return age >= 0 ? age + ' 岁' : '—'
}

async function loadPending() {
  pendingLoading.value = true
  try {
    const data = await regApi.list({ page: pendingPage.value, page_size: pendingPageSize.value, status: 'PENDING_AUDIT', keyword: pendingKeyword.value || undefined })
    pendingList.value = data.list || []
    pendingTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { pendingLoading.value = false }
}
function onPendingPage(p) { pendingPage.value = p; loadPending() }

async function loadReports() {
  reportLoading.value = true
  try {
    const data = await reportApi.list({
      page: reportPage.value, page_size: reportPageSize.value,
      keyword: reportQuery.keyword || undefined,
      overall_result: reportQuery.overall_result || undefined,
      status: reportQuery.status || undefined,
    })
    reportList.value = data.list || []
    reportTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { reportLoading.value = false }
}
function onReportPage(p) { reportPage.value = p; loadReports() }
function onReportSize(s) { reportPageSize.value = s; reportPage.value = 1; loadReports() }

function onTabChange(name) {
  if (name === 'pending') loadPending()
  else loadReports()
}

const markVisible = ref(false)
const markRegId = ref(null)
const markReportId = ref(null)
const markPerson = ref({})
const markedRegIds = ref(new Set())

async function loadMarkedRegs() {
  try {
    const data = await blacklistApi.list({ status: 'ACTIVE', page: 1, page_size: 1000 })
    markedRegIds.value = new Set((data.list || []).map((r) => r.reg_id).filter(Boolean))
  } catch (e) { /* ignore */ }
}

function openReportMark(row) {
  markRegId.value = row.reg_id
  markReportId.value = row.id
  markPerson.value = {
    person_id: row.person_id || null,
    name: row.person_name || '',
    gender: row.gender || '',
    id_card_no: row.id_card_no || '',
  }
  markVisible.value = true
}

function openAuditMark() {
  if (!auditDetail.value) return
  markRegId.value = auditDetail.value.id
  markReportId.value = auditDetail.value.report?.id || null
  markPerson.value = auditDetail.value.person || {}
  markVisible.value = true
}

function onMarked() {
  loadMarkedRegs()
}

async function openAudit(row) {
  try {
    auditDetail.value = await regApi.get(row.id)
    auditForm.overall_result = 'PASS'
    auditForm.chief_opinion = ''
    auditSummaries.value = []
    auditVisible.value = true
    examApi.summaries({ reg_id: row.id })
      .then((d) => { auditSummaries.value = d.list || [] })
      .catch(() => { /* 小结加载失败不阻塞审核 */ })
  } catch (e) { /* ignore */ }
}

async function submitAudit() {
  if (unfinishedCount.value > 0) {
    ElMessage.warning(`尚有 ${unfinishedCount.value} 个科室项目未完成检查，不能提交总检`)
    return
  }
  savingAudit.value = true
  try {
    const res = await regApi.audit(auditDetail.value.id, {
      chief_opinion: auditForm.chief_opinion || null,
      overall_result: auditForm.overall_result,
    })
    ElMessage.success(`总检审核完成，报告编号已生成（report_id=${res.report_id}）`)
    auditVisible.value = false
    loadPending()
    loadReports()
  } catch (e) { /* 拦截器已提示 */ } finally { savingAudit.value = false }
}

function openPreview(row) {
  router.push({ path: '/business/report-preview', query: { report_id: row.id } })
}

async function openReport(row) {
  try {
    reportDetail.value = await reportApi.get(row.id)
    reportVisible.value = true
  } catch (e) { /* ignore */ }
}

async function issueReport(row) {
  try {
    await ElMessageBox.confirm(`确认出具登记单「${row.reg_no}」的体检报告？`, '出具报告', { type: 'success' })
    await regApi.issueReport(row.reg_id)
    ElMessage.success('报告已出具，可打印')
    loadReports()
  } catch (e) { /* 取消或失败 */ }
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))
}
async function printReport(row) {
  let r = row
  if (!r.items) {
    try { r = await reportApi.get(row.id) } catch (e) { return }
  }
  const items = (r.items || []).map((it, i) => `<tr><td>${i + 1}</td><td>${esc(it.item_name)}</td><td>${esc(it.result)}</td><td>${esc(it.conclusion || '')}</td><td>${it.abnormal_flag ? '异常' : '正常'}</td></tr>`).join('')
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>体检报告 ${esc(r.report_no)}</title>
  <style>
    body{font-family:"Microsoft YaHei",sans-serif;color:#1a2b22;margin:0;padding:34px 42px;font-size:13px}
    .head{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid #0f5132;padding-bottom:12px;margin-bottom:18px}
    .brand{font-size:24px;font-weight:700;letter-spacing:4px;color:#0f5132}.brand small{display:block;font-size:11px;letter-spacing:2px;color:#8a7a4f;margin-top:4px}
    .no{text-align:right;font-size:12px;color:#555}
    h2{text-align:center;font-size:20px;letter-spacing:8px;margin:4px 0 18px}
    table.info{width:100%;border-collapse:collapse;margin-bottom:14px}table.info td{border:1px solid #9bb3a6;padding:7px 10px}table.info .lab{background:#eef4f0;width:100px;font-weight:600;color:#33503f}
    .concl{text-align:center;font-size:16px;font-weight:700;padding:10px;margin:6px 0 16px;border:1px solid #0f5132;border-radius:6px;color:#0f5132}
    table.detail{width:100%;border-collapse:collapse}table.detail th,table.detail td{border:1px solid #9bb3a6;padding:8px 10px;text-align:left}table.detail th{background:#0f5132;color:#fff}
    .opinion{border:1px solid #9bb3a6;border-radius:6px;padding:12px 14px;line-height:1.9;min-height:60px;margin-top:8px;white-space:pre-wrap}
    .sign{display:flex;justify-content:space-between;margin-top:30px;color:#444}
    .note{margin-top:18px;font-size:11px;color:#888;border-top:1px dashed #bbb;padding-top:10px;line-height:1.8}
    @media print{body{padding:16px 20px}.noprint{display:none}}
  </style></head><body>
    <div class="head"><div class="brand">体检康<small>TIJIAN KANG · 健康体检中心</small></div><div class="no">报告编号：${esc(r.report_no)}<br>打印时间：${new Date().toLocaleString('zh-CN')}</div></div>
    <h2>健 康 体 检 报 告</h2>
    <table class="info">
      <tr><td class="lab">姓名</td><td>${esc(r.person_name)}</td><td class="lab">性别</td><td>${esc(r.gender)}</td><td class="lab">身份证号</td><td>${esc(r.id_card_no)}</td></tr>
      <tr><td class="lab">单位</td><td>${esc(r.unit_name)}</td><td class="lab">主检医师</td><td>${esc(r.chief_doctor_name)}</td><td class="lab">审核时间</td><td>${esc(fmt(r.audit_at))}</td></tr>
    </table>
    <div class="concl">总体结论：${esc(overallText(r.overall_result))}</div>
    <table class="detail"><thead><tr><th style="width:48px">序号</th><th>检查项目</th><th style="width:150px">检查结果</th><th style="width:100px">结论</th><th style="width:70px">异常</th></tr></thead><tbody>${rows || '<tr><td colspan="5" style="text-align:center;color:#999">无明细</td></tr>'}</tbody></table>
    <div class="form-section-title" style="font-weight:700;margin:18px 0 6px">主检医师意见</div>
    <div class="opinion">${esc(r.chief_opinion || '—')}</div>
    <div class="sign"><span>主检医师签字：____________</span><span>体检康健康体检中心（盖章）</span><span>日期：${esc(fmt(r.audit_at).slice(0,10))}</span></div>
    <div class="note">本报告仅对本次体检标本及检查项目负责；如有异常请遵医嘱复查。报告一式两份，体检者与体检中心各执一份。</div>
    <div class="noprint" style="text-align:center;margin-top:20px"><button onclick="window.print()" style="padding:8px 26px;background:#0f5132;color:#fff;border:0;border-radius:6px;font-size:14px;cursor:pointer">打 印</button></div>
  </body></html>`
  const w = window.open('', '_blank', 'width=920,height=780')
  if (!w) { ElMessage.warning('浏览器拦截了打印窗口，请允许弹出窗口'); return }
  w.document.open(); w.document.write(html); w.document.close()
  w.focus()
  setTimeout(() => { try { w.print() } catch (e) { /* 手动打印 */ } }, 400)
  try { await reportApi.print(r.id) } catch (e) { /* 打印标记失败不阻塞 */ }
  loadReports()
}

onMounted(() => {
  if (route.query.tab === 'reports') activeTab.value = 'reports'
  loadPending()
  loadReports()
  loadOpinionTemplates()
  loadMarkedRegs()
})
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.biz-tabs { padding: 4px 18px 0; }
.toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 6px 0 14px; }
.search-input { width: 220px; }
.filter-select { width: 140px; }
.toolbar-tip { color: var(--el-text-color-secondary); font-size: 12px; margin-left: 4px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
.muted { color: var(--el-text-color-secondary); font-size: 12px; }
.audit-progress { display: flex; align-items: center; gap: 10px; margin: 14px 0; font-size: 13px; }
.form-section-title { font-size: 13px; font-weight: 700; margin: 18px 0 10px; padding-left: 9px; border-left: 3px solid var(--el-color-primary); }
.drawer-footer { display: flex; justify-content: flex-end; gap: 10px; margin-top: 22px; padding-top: 16px; border-top: 1px solid var(--el-border-color-lighter); }
.report-head { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 16px; }
.report-brand { font-size: 19px; font-weight: 700; letter-spacing: 2px; color: var(--el-color-primary); }
.report-no { font-size: 12px; color: var(--el-text-color-secondary); }
.opinion-box { border: 1px solid var(--el-border-color); border-radius: 6px; padding: 12px 14px; line-height: 1.9; white-space: pre-wrap; min-height: 60px; background: var(--el-fill-color-light); }
.opinion-quick { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }
.quick-label { font-size: 12px; color: var(--el-text-color-secondary); }
.quick-tag { cursor: pointer; }
.quick-tag:hover { color: var(--el-color-primary); border-color: var(--el-color-primary); }
.dept-summary-list { display: flex; flex-direction: column; gap: 10px; margin-bottom: 6px; }
.dept-summary-card { border: 1px solid var(--el-border-color-lighter); border-radius: 8px; padding: 10px 12px; background: var(--el-fill-color-light); }
.dept-summary-head { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.dept-summary-name { font-weight: 700; font-size: 13px; color: var(--el-color-primary); }
.dept-summary-head .muted { font-size: 12px; }
.merge-btn { margin-left: auto; }
.dept-summary-body { white-space: pre-wrap; line-height: 1.8; font-size: 13px; color: var(--el-text-color-primary); }
.empty-summary { font-size: 12px; padding: 4px 2px 10px; }
</style>
