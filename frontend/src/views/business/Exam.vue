<template>
  <div class="exam-page">
    <div class="k-card table-card">
      <el-tabs v-model="activeTab" class="biz-tabs" @tab-change="onTabChange">
        <!-- 科室批量录入 -->
        <el-tab-pane label="科室批量录入" name="entry">
          <div class="toolbar">
            <el-select v-model="deptId" placeholder="检查科室" class="filter-select" @change="onDeptChange">
              <el-option v-for="d in deptOptions" :key="d.id" :label="d.dept_name" :value="d.id" />
            </el-select>
            <el-select v-model="doctorId" placeholder="录入医生（默认当前登录人）" clearable filterable class="doctor-select">
              <el-option v-for="u in doctorOptions" :key="u.id" :label="`${u.real_name || u.username}`" :value="u.id" />
            </el-select>
            <el-input v-model="batchNo" placeholder="批次号（可选）" class="batch-input" />
            <el-select v-model="queueStatus" placeholder="指引状态" class="status-select" @change="loadOrders">
              <el-option label="待检" value="PENDING" />
              <el-option label="已检" value="DONE" />
              <el-option label="全部" value="" />
            </el-select>
            <el-input v-model="keyword" placeholder="登记号 / 姓名 / 项目" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadOrders" @clear="loadOrders" />
            <el-button type="primary" :icon="Search" @click="loadOrders">查询</el-button>
            <el-button :icon="Refresh" @click="loadOrders">刷新</el-button>
            <span class="toolbar-tip">先在「结果值」列录入，再勾选要提交的行（可跨患者，未填结果的行自动跳过），点「提交勾选」；也可点行内「提交」只提交该患者，或「批量提交全部」；数值超范围自动标异常，全部完成后转入总检</span>
          </div>

          <el-table :data="rows" v-loading="loading" stripe border size="small" max-height="540" class="entry-table" :row-class-name="entryRowClass" @selection-change="onSelectionChange">
            <el-table-column type="selection" width="42" />
            <el-table-column type="index" label="序号" width="56" align="center" />
            <el-table-column prop="reg_no" label="登记号" width="140" />
            <el-table-column prop="person_name" label="姓名" width="84" />
            <el-table-column prop="item_name" label="检查项目" min-width="150" show-overflow-tooltip />
            <el-table-column label="参考范围" width="118">
              <template #default="{ row }"><span class="muted">{{ row.reference_range || '—' }}</span></template>
            </el-table-column>
            <el-table-column label="结果值" width="140">
              <template #default="{ row }">
                <el-input v-model="row.result_value" size="small" placeholder="定性结果" />
              </template>
            </el-table-column>
            <el-table-column label="数值" width="120">
              <template #default="{ row }">
                <el-input-number v-model="row.result_num" :min="0" :precision="2" :controls="false" size="small" class="full" placeholder="数值" @change="onNumChange(row)" />
              </template>
            </el-table-column>
            <el-table-column label="单位" width="70">
              <template #default="{ row }"><span class="muted">{{ row.unit || '—' }}</span></template>
            </el-table-column>
            <el-table-column label="异常" width="62" align="center">
              <template #default="{ row }">
                <el-switch v-model="row.is_abnormal" :active-value="1" :inactive-value="0" size="small" />
              </template>
            </el-table-column>
            <el-table-column label="状态" width="104">
              <template #default="{ row }">
                <el-select v-model="row.result_status" size="small" class="full">
                  <el-option label="正常" value="NORMAL" />
                  <el-option label="建议复查" value="RECHECK" />
                  <el-option label="弃检" value="SKIP" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="结论" width="130">
              <template #default="{ row }">
                <el-select v-model="row.conclusion_code" size="small" clearable placeholder="选择结论" class="full">
                  <el-option v-for="c in conclusionOptions" :key="c.id" :label="c.conclusion_name || c.conclusion_code" :value="c.conclusion_code" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="检查所见" width="170">
              <template #default="{ row }">
                <el-input v-model="row.conclusion_text" size="small" placeholder="检查所见/描述" />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="268" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="success" size="small" :disabled="!rowHasValue(row)" @click="submitPatient(row)">提交</el-button>
                <el-button link type="primary" size="small" @click="openDeptSummary(row)">小结</el-button>
                <el-button link type="primary" size="small" @click="openHistory(row)">历史</el-button>
                <el-tag v-if="markedRegIds.has(row.reg_id)" size="small" type="danger" effect="light">已标识</el-tag>
                <el-button v-else link type="warning" size="small" @click="openExamMark(row)">禁忌</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="submit-bar">
            <span class="filled-tip">已填写 <b>{{ filledCount }}</b> 项结果 · 异常 <b class="abn-count">{{ abnormalCount }}</b> 项 · 复查 <b class="recheck-count">{{ recheckCount }}</b> 项 · 已勾选 <b>{{ selectedRows.length }}</b> 行（<b>{{ selectedSubmittableCount }}</b> 项可提交）</span>
            <el-button :icon="Document" @click="buildSummary">生成小结</el-button>
            <el-button type="success" :icon="Check" :disabled="!selectedSubmittableCount" @click="submitSelected">提交勾选（{{ selectedSubmittableCount }}）</el-button>
            <el-button type="primary" :icon="Check" :loading="saving" @click="submitBatch">批量提交全部</el-button>
          </div>
        </el-tab-pane>

        <!-- 本科室结果记录 -->
        <el-tab-pane label="本科室结果记录" name="records">
          <div class="toolbar">
            <el-select v-model="recordDeptId" placeholder="检查科室" class="filter-select" @change="loadResults">
              <el-option v-for="d in deptOptions" :key="d.id" :label="d.dept_name" :value="d.id" />
            </el-select>
            <el-input v-model="recordKeyword" placeholder="登记号 / 姓名 / 项目" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadResults" @clear="loadResults" />
            <el-button type="primary" :icon="Search" @click="loadResults">查询</el-button>
            <el-button :icon="Refresh" @click="loadResults">刷新</el-button>
          </div>
          <el-table :data="resultList" v-loading="resultLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column prop="dept_name" label="科室" width="130" />
            <el-table-column prop="item_name" label="项目" min-width="150" />
            <el-table-column label="结果" min-width="130">
              <template #default="{ row }">{{ row.result_value || (row.result_num != null ? row.result_num + (row.unit || '') : '—') }}</template>
            </el-table-column>
            <el-table-column prop="conclusion_text" label="检查所见" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ row.conclusion_text || '—' }}</template>
            </el-table-column>
            <el-table-column prop="reference_range" label="参考范围" width="120">
              <template #default="{ row }">{{ row.reference_range || '—' }}</template>
            </el-table-column>
            <el-table-column label="异常" width="76" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.is_abnormal" size="small" type="danger">异常</el-tag>
                <span v-else class="muted">正常</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="84" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.result_status === 'RECHECK'" size="small" type="warning">复查</el-tag>
                <el-tag v-else-if="row.result_status === 'SKIP'" size="small" type="info">弃检</el-tag>
                <el-tag v-else size="small" type="success">正常</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="exam_at" label="检查时间" width="158">
              <template #default="{ row }">{{ fmt(row.exam_at) }}</template>
            </el-table-column>
            <el-table-column label="禁忌" width="92" align="center" fixed="right">
              <template #default="{ row }">
                <el-tag v-if="markedRegIds.has(row.reg_id)" size="small" type="danger" effect="light">已标识</el-tag>
                <el-button v-else link type="warning" size="small" @click="openExamMark(row)">标识</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无检查结果" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, sizes, prev, pager, next" :total="resultTotal" :current-page="resultPage" :page-size="resultPageSize" :page-sizes="[20,50,100]" @current-change="onResultPage" @size-change="onResultSize" />
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 同人历史结果 -->
    <el-dialog v-model="historyVisible" :title="`同人历史结果 · ${historyTitle}`" width="780px" append-to-body>
      <el-table :data="historyList" v-loading="historyLoading" size="small" max-height="420" stripe>
        <el-table-column label="检查时间" width="150">
          <template #default="{ row }">{{ fmt(row.exam_at) }}</template>
        </el-table-column>
        <el-table-column prop="reg_no" label="登记号" width="140" />
        <el-table-column prop="item_name" label="项目" min-width="130" show-overflow-tooltip />
        <el-table-column label="结果" min-width="120">
          <template #default="{ row }">{{ row.result_value || (row.result_num != null ? row.result_num + (row.unit || '') : '—') }}</template>
        </el-table-column>
        <el-table-column prop="reference_range" label="参考范围" width="110" />
        <el-table-column label="异常" width="64" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.is_abnormal" type="danger" size="small">异常</el-tag>
            <span v-else class="muted">正常</span>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无历史结果" :image-size="80" /></template>
      </el-table>
      <template #footer>
        <el-button @click="historyVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 科室小结 -->
    <el-dialog v-model="summaryVisible" title="本科室结果汇总草稿（仅当前列表，复制用；入库请用行内「小结」）" width="680px" append-to-body>
      <el-input v-model="summaryText" type="textarea" :rows="13" placeholder="此处由当前列表已填结果自动汇总，可编辑后复制；它不按患者保存。需要持久化到患者档案，请关闭后点击该行「小结」。" />
      <template #footer>
        <el-button @click="summaryVisible = false">关闭</el-button>
        <el-button :icon="Document" @click="buildSummary">重新生成</el-button>
        <el-button type="primary" :icon="CopyDocument" @click="copySummary">复制小结</el-button>
      </template>
    </el-dialog>

    <!-- 单患者科室小结（按登记单+科室持久化） -->
    <el-dialog v-model="deptSummaryVisible" :title="deptSummaryTitle" width="720px" append-to-body>
      <div v-loading="deptSummaryLoading">
        <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px"
          title="该小结按「登记单 + 科室」保存，总检审核时可查看并并入主检意见；重复保存更新同一份。" />
        <el-input v-model="deptSummaryForm.summary" type="textarea" :rows="14"
          placeholder="请填写本科室对该患者的检查所见与小结意见，保存后入库。" />
      </div>
      <template #footer>
        <el-button @click="deptSummaryVisible = false">关闭</el-button>
        <el-button type="primary" :loading="deptSummarySaving" @click="saveDeptSummary">保存小结</el-button>
      </template>
    </el-dialog>

    <BlacklistMarkDialog
      v-model="markVisible"
      :reg-id="markRegId"
      :person="markPerson"
      source="EXAM"
      title="科室检查 · 禁忌标识"
      @success="onMarked"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Check, Refresh, Search, Document, CopyDocument, Warning } from '@element-plus/icons-vue'
import { blacklistApi, examApi } from '../../api/biz'
import { getDepts, getUsers } from '../../api/system'
import { conclusionsApi, examItemsApi } from '../../api/baseData'
import BlacklistMarkDialog from '../../components/BlacklistMarkDialog.vue'

const route = useRoute()
const activeTab = ref('entry')

const deptOptions = ref([])
const doctorOptions = ref([])
const conclusionOptions = ref([])
const itemMap = ref({})

const deptId = ref(null)
const doctorId = ref(null)
const batchNo = ref('')
const queueStatus = ref('PENDING')
const keyword = ref('')
const rows = ref([])
const loading = ref(false)
const saving = ref(false)
const selectedRows = ref([])

const recordDeptId = ref(null)
const recordKeyword = ref('')
const resultList = ref([])
const resultTotal = ref(0)
const resultPage = ref(1)
const resultPageSize = ref(20)
const resultLoading = ref(false)

// 同人历史
const historyVisible = ref(false)
const historyLoading = ref(false)
const historyList = ref([])
const historyTitle = ref('')

// 科室小结
const summaryVisible = ref(false)
const summaryText = ref('')

const filledCount = computed(() => rows.value.filter((r) => (r.result_value && r.result_value.trim()) || r.result_num != null).length)
const abnormalCount = computed(() => rows.value.filter((r) => r.is_abnormal).length)
const recheckCount = computed(() => rows.value.filter((r) => r.result_status === 'RECHECK').length)
const selectedSubmittableCount = computed(() => selectedRows.value.filter(rowHasValue).length)
const deptName = computed(() => deptOptions.value.find((d) => d.id === deptId.value)?.dept_name || '')

// 单患者科室小结（按登记单+科室持久化）
const deptSummaryVisible = ref(false)
const deptSummaryLoading = ref(false)
const deptSummarySaving = ref(false)
const deptSummaryForm = ref({ reg_id: null, dept_id: null, person_name: '', reg_no: '', summary: '', id: null })
const deptSummaryTitle = computed(() => `科室小结 · ${deptSummaryForm.value.person_name || ''}（${deptSummaryForm.value.reg_no || ''}）· ${deptName.value || ''}`)

function fmt(v) { return v ? String(v).replace('T', ' ').slice(0, 16) : '—' }

function formatRef(meta) {
  const lo = meta.ref_min
  const hi = meta.ref_max
  if (lo != null && hi != null) return `${lo} ~ ${hi}`
  if (lo != null) return `≥ ${lo}`
  if (hi != null) return `≤ ${hi}`
  return meta.reference_range || '—'
}

function displayResult(r) {
  if (r.result_value && r.result_value.trim()) return r.result_value.trim()
  if (r.result_num != null) return `${r.result_num}${r.unit || ''}`
  return '—'
}

async function loadBase() {
  const [d, u, c, items] = await Promise.allSettled([
    getDepts(),
    getUsers({ page: 1, page_size: 200 }),
    conclusionsApi.list({ page: 1, page_size: 200 }),
    examItemsApi.list({ page: 1, page_size: 500 }),
  ])
  deptOptions.value = d.status === 'fulfilled' ? (d.value || []) : []
  doctorOptions.value = u.status === 'fulfilled' ? (u.value.list || []) : []
  conclusionOptions.value = c.status === 'fulfilled' ? (c.value.list || []) : []
  const itemList = items.status === 'fulfilled' ? (items.value.list || []) : []
  itemMap.value = Object.fromEntries(itemList.map((it) => [it.id, it]))
}

async function loadOrders() {
  selectedRows.value = []
  if (!deptId.value) { rows.value = []; return }
  loading.value = true
  try {
    const data = await examApi.orders({
      page: 1, page_size: 300,
      dept_id: deptId.value,
      status: queueStatus.value || undefined,
      keyword: keyword.value || undefined,
      reg_id: route.query.reg_id ? Number(route.query.reg_id) : undefined,
    })
    rows.value = (data.list || []).map((o) => {
      const meta = itemMap.value[o.exam_item_id] || {}
      const metaRef = formatRef(meta)
      return {
        ...o,
        result_value: o.result_value || '',
        result_num: o.result_num ?? null,
        unit: meta.unit || o.result_unit || o.unit || '',
        ref_min: meta.ref_min ?? null,
        ref_max: meta.ref_max ?? null,
        reference_range: metaRef !== '—' ? metaRef : (o.result_ref || '—'),
        is_abnormal: o.is_abnormal ?? 0,
        conclusion_code: o.conclusion_code || '',
        conclusion_text: o.conclusion_text || '',
        result_status: o.result_status || 'NORMAL',
        doctor_id: o.doctor_id || null,
        exam_at: o.exam_at || null,
      }
    })
  } catch (e) { /* ignore */ } finally { loading.value = false }
}

function onDeptChange() {
  recordDeptId.value = deptId.value
  loadOrders()
}

// 数值录入后按参考范围自动判定异常（医生仍可手动覆盖）
function onNumChange(row) {
  if (row.result_num == null || Number.isNaN(Number(row.result_num))) return
  const v = Number(row.result_num)
  const lo = row.ref_min != null ? Number(row.ref_min) : null
  const hi = row.ref_max != null ? Number(row.ref_max) : null
  if (lo != null && hi != null) row.is_abnormal = v < lo || v > hi ? 1 : 0
  else if (lo != null) row.is_abnormal = v < lo ? 1 : 0
  else if (hi != null) row.is_abnormal = v > hi ? 1 : 0
}

function entryRowClass({ row }) {
  if (row.result_status === 'SKIP') return 'row-skip'
  if (row.is_abnormal) return 'row-abnormal'
  return ''
}

function rowHasValue(r) {
  return !!(r.result_value && r.result_value.trim()) || r.result_num != null
}

function onSelectionChange(sel) {
  selectedRows.value = sel
}

function buildItem(r) {
  return {
    reg_id: r.reg_id,
    order_id: r.id,
    exam_item_id: r.exam_item_id,
    item_name: r.item_name,
    result_value: r.result_value ? r.result_value.trim() : null,
    result_num: r.result_num,
    unit: r.unit || null,
    reference_range: r.reference_range && r.reference_range !== '—' ? r.reference_range : null,
    is_abnormal: r.is_abnormal ? 1 : 0,
    conclusion_code: r.conclusion_code || null,
    conclusion_text: r.conclusion_text ? String(r.conclusion_text).trim() : null,
    result_status: r.result_status || 'NORMAL',
  }
}

async function doSubmit(items, successMsg) {
  if (!items.length) { ElMessage.warning('请先填写至少一项检查结果'); return }
  saving.value = true
  try {
    const res = await examApi.batchResults({
      dept_id: deptId.value,
      doctor_id: doctorId.value || null,
      batch_no: batchNo.value || null,
      items,
    })
    ElMessage.success(successMsg ? successMsg(res) : `已保存 ${res.saved} 项结果，涉及 ${res.reg_count} 张登记单`)
    selectedRows.value = []
    await loadOrders()
    loadResults()
  } catch (e) { /* 拦截器已提示 */ } finally { saving.value = false }
}

function submitBatch() {
  const items = rows.value.filter(rowHasValue).map(buildItem)
  return doSubmit(items)
}

function submitSelected() {
  const items = selectedRows.value.filter(rowHasValue).map(buildItem)
  if (!items.length) {
    ElMessage.warning('勾选的行还没有填写结果，请先在「结果值」列录入')
    return
  }
  return doSubmit(items, (res) => `已提交勾选 ${res.saved} 项结果，涉及 ${res.reg_count} 张登记单`)
}

function submitPatient(row) {
  const items = rows.value.filter((r) => r.reg_id === row.reg_id && rowHasValue(r)).map(buildItem)
  return doSubmit(items, (res) => `患者 ${row.person_name || row.reg_no} 已提交 ${res.saved} 项结果`)
}

const markVisible = ref(false)
const markRegId = ref(null)
const markPerson = ref({})
const markedRegIds = ref(new Set())

async function loadMarkedRegs() {
  try {
    const data = await blacklistApi.list({ status: 'ACTIVE', page: 1, page_size: 1000 })
    markedRegIds.value = new Set((data.list || []).map((r) => r.reg_id).filter(Boolean))
  } catch (e) { /* ignore */ }
}

function openExamMark(row) {
  markRegId.value = row.reg_id
  markPerson.value = {
    person_id: row.person_id || null,
    name: row.person_name || '',
    gender: row.gender || '',
    id_card_no: row.id_card_no || '',
  }
  markVisible.value = true
}

function onMarked() {
  loadMarkedRegs()
}

async function openHistory(row) {
  if (!row.person_id) { ElMessage.info('该指引单缺少人员档案，无法查询历史'); return }
  historyTitle.value = `${row.person_name || ''} · ${row.item_name || ''}`
  historyVisible.value = true
  historyLoading.value = true
  historyList.value = []
  try {
    const d = await examApi.results({ person_id: row.person_id, page: 1, page_size: 50 })
    historyList.value = d.list || []
  } catch (e) { /* ignore */ } finally { historyLoading.value = false }
}

function buildSummary() {
  const filled = rows.value.filter((r) => (r.result_value && r.result_value.trim()) || r.result_num != null)
  if (!filled.length) { ElMessage.warning('请先录入结果再生成小结'); return }
  const abn = filled.filter((r) => r.is_abnormal)
  const recheck = filled.filter((r) => r.result_status === 'RECHECK')
  const skip = filled.filter((r) => r.result_status === 'SKIP')
  const lines = []
  lines.push(`【科室录入小结】${deptName.value || '本科室'}${batchNo.value ? ' · 批次 ' + batchNo.value : ''}：共录入 ${filled.length} 项，异常 ${abn.length} 项，建议复查 ${recheck.length} 项，弃检 ${skip.length} 项。`)
  if (abn.length) {
    lines.push('异常项目：')
    abn.forEach((r) => lines.push(`· ${r.item_name}：${displayResult(r)}（参考 ${r.reference_range || '—'}）`))
  }
  if (recheck.length) lines.push(`建议复查：${recheck.map((r) => r.item_name).join('、')}。`)
  if (skip.length) lines.push(`弃检项目：${skip.map((r) => r.item_name).join('、')}。`)
  lines.push('以上结果由科室医生录入，最终结论以主检医师审核为准。')
  summaryText.value = lines.join('\n')
  summaryVisible.value = true
}

async function copySummary() {
  try {
    await navigator.clipboard.writeText(summaryText.value)
    ElMessage.success('小结已复制到剪贴板')
  } catch (e) {
    ElMessage.warning('复制失败，请手动选择文本复制')
  }
}

// 打开某患者在当前科室的持久化小结并回显
async function openDeptSummary(row) {
  if (!deptId.value) { ElMessage.warning('请先选择检查科室'); return }
  deptSummaryForm.value = {
    reg_id: row.reg_id,
    dept_id: deptId.value,
    person_name: row.person_name || '',
    reg_no: row.reg_no || '',
    summary: '',
    id: null,
  }
  deptSummaryVisible.value = true
  deptSummaryLoading.value = true
  try {
    const data = await examApi.summaries({ reg_id: row.reg_id, dept_id: deptId.value })
    if (data) {
      deptSummaryForm.value.id = data.id
      deptSummaryForm.value.summary = data.summary || ''
    }
  } catch (e) { /* 拦截器已提示 */ } finally {
    deptSummaryLoading.value = false
  }
}

// 保存（新增/更新同一 reg+dept 小结）
async function saveDeptSummary() {
  const summary = (deptSummaryForm.value.summary || '').trim()
  if (!summary) { ElMessage.warning('请填写小结内容'); return }
  deptSummarySaving.value = true
  try {
    const res = await examApi.saveSummary({
      reg_id: deptSummaryForm.value.reg_id,
      dept_id: deptSummaryForm.value.dept_id,
      summary,
      doctor_id: doctorId.value || null,
      batch_no: batchNo.value || null,
    })
    if (res && res.id) deptSummaryForm.value.id = res.id
    ElMessage.success('科室小结已保存')
    deptSummaryVisible.value = false
  } catch (e) { /* 拦截器已提示 */ } finally {
    deptSummarySaving.value = false
  }
}

async function loadResults() {
  resultLoading.value = true
  try {
    const data = await examApi.results({
      page: resultPage.value, page_size: resultPageSize.value,
      dept_id: recordDeptId.value || undefined,
      keyword: recordKeyword.value || undefined,
    })
    resultList.value = data.list || []
    resultTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { resultLoading.value = false }
}
function onResultPage(p) { resultPage.value = p; loadResults() }
function onResultSize(s) { resultPageSize.value = s; resultPage.value = 1; loadResults() }

function onTabChange(name) {
  if (name === 'records') loadResults()
}

onMounted(async () => {
  await loadBase()
  if (route.query.dept_id) {
    deptId.value = Number(route.query.dept_id)
    recordDeptId.value = deptId.value
  } else if (deptOptions.value.length) {
    deptId.value = deptOptions.value[0].id
  }
  if (route.query.tab === 'records') activeTab.value = 'records'
  if (route.query.status !== undefined) queueStatus.value = String(route.query.status)
  loadOrders()
  loadResults()
  loadMarkedRegs()
})
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.biz-tabs { padding: 4px 18px 0; }
.toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 6px 0 14px; }
.filter-select { width: 150px; }
.doctor-select { width: 190px; }
.batch-input { width: 150px; }
.status-select { width: 120px; }
.search-input { width: 210px; }
.toolbar-tip { color: var(--el-text-color-secondary); font-size: 12px; margin-left: 4px; }
.entry-table { margin-top: 4px; }
.full { width: 100%; }
.muted { color: var(--el-text-color-secondary); font-size: 12px; }
.submit-bar { display: flex; justify-content: flex-end; align-items: center; gap: 14px; padding: 14px 4px 0; }
.filled-tip { font-size: 13px; color: var(--el-text-color-secondary); margin-right: auto; }
.filled-tip b { color: var(--el-color-primary); font-size: 15px; margin: 0 2px; }
.abn-count { color: var(--el-color-danger); }
.recheck-count { color: var(--el-color-warning); }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
.entry-table :deep(.row-abnormal td) { background-color: var(--el-color-danger-light-9) !important; }
.entry-table :deep(.row-skip td) { background-color: var(--el-fill-color-light) !important; color: var(--el-text-color-secondary); }
.summary-box {
  white-space: pre-wrap;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  padding: 16px 18px;
  line-height: 1.9;
  font-size: 13px;
  color: var(--el-text-color-primary);
  max-height: 340px;
  overflow: auto;
}

/* 表格复选框加粗加深边框，避免在条纹行 / 主题背景下看不清（含表头全选框） */
.entry-table :deep(.el-checkbox__inner) {
  border-width: 1.5px;
  border-color: #7a808a;
  background-color: var(--el-bg-color, #ffffff);
  border-radius: 3px;
}
.entry-table :deep(.el-checkbox__input:hover .el-checkbox__inner),
.entry-table :deep(.el-checkbox__inner:hover) {
  border-color: var(--el-color-primary);
}
.entry-table :deep(.el-checkbox__input.is-checked .el-checkbox__inner) {
  border-color: var(--el-color-primary);
  background-color: var(--el-color-primary);
}
.entry-table :deep(.el-checkbox__input.is-focus .el-checkbox__inner) {
  border-color: var(--el-color-primary);
}
.entry-table :deep(.el-checkbox__input.is-disabled .el-checkbox__inner) {
  border-color: #c0c4cc;
  background-color: var(--el-disabled-bg-color, #f5f7fa);
}
</style>
