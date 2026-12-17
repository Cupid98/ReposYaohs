<template>
  <div class="cert-page">
    <el-tabs v-model="activeTab" class="cert-tabs" @tab-change="onTabChange">
      <!-- ===================== Tab1 证件打印预览 ===================== -->
      <el-tab-pane label="证件打印预览" name="print">
        <!-- 屏幕工具条（打印隐藏） -->
        <div class="toolbar no-print">
          <div class="tb-left">
            <div class="tb-title">证件打印中心</div>
            <div class="tb-sub">合格人员健康证 / 培训证版式预览、批量打印与正式发证</div>
          </div>
          <div class="tb-right">
            <el-radio-group v-model="certFilter" size="default" @change="onFilterChange">
              <el-radio-button value="">全部证类</el-radio-button>
              <el-radio-button value="CERT_HEALTH">健康证</el-radio-button>
              <el-radio-button value="CERT_TRAIN">培训证</el-radio-button>
            </el-radio-group>
            <el-input
              v-model="keyword"
              class="kw-input"
              placeholder="姓名 / 登记号 / 身份证 / 报告号"
              :prefix-icon="Search"
              clearable
              @keyup.enter="onSearch"
            />
            <el-button :icon="Search" type="primary" @click="onSearch">查询</el-button>
            <el-button :icon="Refresh" @click="loadCandidates">刷新</el-button>
            <el-button type="warning" :icon="CircleCheck" :disabled="!selectedRows.length" @click="issueBatch">
              批量发证{{ selectedRows.length ? ` ${selectedRows.length} 张` : '' }}
            </el-button>
            <el-button type="success" :icon="Printer" :disabled="!previewRows.length" @click="doPrint">
              打印{{ selectedRows.length ? `勾选 ${selectedRows.length} 张` : '预览证件' }}
            </el-button>
          </div>
        </div>

        <!-- 候选列表 -->
        <div class="panel no-print">
          <div class="panel-head">
            <span class="panel-title">可发证人员</span>
            <span class="panel-tip">仅显示总检审核合格（PASS / AUDITED）的登记单；勾选多行可批量打印或批量发证</span>
          </div>
          <el-table
            :data="list"
            v-loading="loading"
            stripe
            height="300"
            @selection-change="onSelectionChange"
            @row-click="onRowClick"
          >
            <el-table-column type="selection" width="42" />
            <el-table-column prop="reg_no" label="登记号" width="140" />
            <el-table-column prop="person_name" label="姓名" width="80" />
            <el-table-column prop="gender" label="性别" width="60" />
            <el-table-column label="年龄" width="60">
              <template #default="{ row }">{{ row.age != null ? row.age + ' 岁' : '—' }}</template>
            </el-table-column>
            <el-table-column label="身份证号" width="180">
              <template #default="{ row }">{{ maskId(row.id_card_no) }}</template>
            </el-table-column>
            <el-table-column prop="unit_name" label="单位" min-width="150" show-overflow-tooltip />
            <el-table-column label="证类" width="96">
              <template #default="{ row }">
                <el-tag :type="row.cert_type === 'CERT_TRAIN' ? 'warning' : 'success'" effect="light" size="small">
                  {{ row.cert_type_name || certText(row.cert_type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="report_no" label="报告号" width="150" />
            <el-table-column label="正式证号" width="160">
              <template #default="{ row }">
                <span v-if="row.issued_cert_no" class="cert-no-issued">{{ row.issued_cert_no }}</span>
                <span v-else class="muted">未发证</span>
              </template>
            </el-table-column>
            <el-table-column prop="issue_date" label="审核日期" width="110" />
            <el-table-column prop="valid_until" label="有效期至" width="110" />
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click.stop="previewOne(row)">预览</el-button>
                <el-button v-if="!row.issued_cert_no" link type="success" size="small" @click.stop="issueOne(row)">发证</el-button>
                <el-tag v-else type="success" size="small" effect="light">已发证</el-tag>
              </template>
            </el-table-column>
          </el-table>
          <div class="pager">
            <el-pagination
              background
              layout="total, prev, pager, next"
              :total="total"
              :page-size="pageSize"
              :current-page="page"
              @current-change="onPageChange"
            />
          </div>
        </div>

        <!-- 打印预览区 -->
        <div class="print-area">
          <div v-if="!previewRows.length" class="empty-tip no-print">
            <el-icon :size="40"><Document /></el-icon>
            <div>勾选左侧人员，或点击「预览」查看证件版式</div>
          </div>

          <div v-for="(row, idx) in previewRows" :key="row.reg_id" class="cert-print-page">
            <div class="page-top no-print">
              <span>证件预览 {{ idx + 1 }} / {{ previewRows.length }}</span>
              <el-button link type="primary" size="small" @click="doPrint">打印本张</el-button>
            </div>

            <!-- 证件卡片（屏幕与打印共用） -->
            <div class="cert-card" :class="row.cert_type === 'CERT_TRAIN' ? 'is-train' : 'is-health'">
              <div class="cc-head">
                <div class="cc-org">体检康健康体检中心</div>
                <div class="cc-title">{{ row.cert_type === 'CERT_TRAIN' ? '从业人员培训合格证' : '从业人员健康证明' }}</div>
                <div class="cc-en">{{ row.cert_type === 'CERT_TRAIN' ? 'TRAINING CERTIFICATE' : 'HEALTH CERTIFICATE' }}</div>
              </div>

              <div class="cc-body">
                <div class="cc-photo">
                  <el-icon :size="30"><User /></el-icon>
                  <span>近期免冠照片</span>
                </div>

                <div class="cc-info">
                  <div class="cc-row">
                    <span class="k">姓名</span><span class="v strong">{{ row.person_name }}</span>
                    <span class="k">性别</span><span class="v">{{ row.gender || '—' }}</span>
                    <span class="k">年龄</span><span class="v">{{ row.age != null ? row.age + ' 岁' : '—' }}</span>
                  </div>
                  <div class="cc-row">
                    <span class="k">身份证号</span><span class="v wide">{{ row.id_card_no || '—' }}</span>
                  </div>
                  <div class="cc-row">
                    <span class="k">单位</span><span class="v wide">{{ row.unit_name || '—' }}</span>
                  </div>
                  <div class="cc-row">
                    <span class="k">体检结论</span><span class="v pass">合格</span>
                    <span class="k">证号</span>
                    <span class="v cert-no">{{ row.issued_cert_no || row.cert_no_preview }}</span>
                  </div>
                  <div class="cc-row">
                    <span class="k">签发日期</span><span class="v">{{ row.issued_at || row.issue_date || '—' }}</span>
                    <span class="k">有效期至</span><span class="v">{{ row.valid_until || '—' }}</span>
                  </div>
                </div>

                <div class="cc-qr">
                  <div class="qr-box"><span>QR</span></div>
                  <div class="qr-txt">扫码核验</div>
                </div>
              </div>

              <div class="cc-foot">
                <div class="cc-seal">体检康<br />体检专用章</div>
                <div class="cc-issue">签发机构：体检康健康体检中心（盖章）</div>
              </div>

              <div v-if="!row.issued_cert_no" class="cc-preview-tag">演示预览号 · 正式发证时生成并持久化</div>
            </div>

            <div class="page-note">
              本证件仅为体检合格证明打印样张，正式证件以发证系统记录与盖章原件为准；
              有效期 {{ row.valid_months || 12 }} 个月，逾期需重新体检。打印日期：{{ today }}。
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- ===================== Tab2 发证台账 ===================== -->
      <el-tab-pane label="发证台账" name="records">
        <div class="panel no-print">
          <div class="panel-head">
            <span class="panel-title">正式发证台账</span>
            <span class="panel-tip">正式证号持久化记录；「打印」累计打印次数，证件版式请在「证件打印预览」页打印</span>
          </div>
          <div class="rec-toolbar">
            <el-radio-group v-model="recCertType" size="default" @change="onRecSearch">
              <el-radio-button value="">全部证类</el-radio-button>
              <el-radio-button value="CERT_HEALTH">健康证</el-radio-button>
              <el-radio-button value="CERT_TRAIN">培训证</el-radio-button>
            </el-radio-group>
            <el-select v-model="recStatus" placeholder="全部状态" clearable style="width: 130px" @change="onRecSearch">
              <el-option label="已发证" value="ISSUED" />
              <el-option label="已作废" value="REVOKED" />
            </el-select>
            <el-input
              v-model="recKeyword"
              class="kw-input"
              placeholder="姓名 / 证号 / 登记号"
              :prefix-icon="Search"
              clearable
              @keyup.enter="onRecSearch"
            />
            <el-button :icon="Search" type="primary" @click="onRecSearch">查询</el-button>
            <el-button :icon="Refresh" @click="loadRecords">刷新</el-button>
          </div>

          <el-table :data="records" v-loading="recLoading" stripe>
            <el-table-column prop="cert_no" label="正式证号" width="170">
              <template #default="{ row }"><span class="cert-no-issued">{{ row.cert_no }}</span></template>
            </el-table-column>
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column label="证类" width="96">
              <template #default="{ row }">
                <el-tag :type="row.cert_type === 'CERT_TRAIN' ? 'warning' : 'success'" size="small" effect="light">
                  {{ row.cert_type_name || certText(row.cert_type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="issue_date" label="签发日期" width="110" />
            <el-table-column prop="expire_date" label="有效期至" width="110" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 'ISSUED' ? 'success' : 'info'" size="small">
                  {{ row.status === 'ISSUED' ? '已发证' : '已作废' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="print_count" label="打印次数" width="90" align="center" />
            <el-table-column prop="issued_by_name" label="发证操作人" width="110" />
            <el-table-column label="操作" width="90" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="printRecord(row)">打印</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div class="pager">
            <el-pagination
              background
              layout="total, prev, pager, next"
              :total="recTotal"
              :page-size="recPageSize"
              :current-page="recPage"
              @current-change="onRecPage"
            />
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Printer, User, Document, CircleCheck } from '@element-plus/icons-vue'
import { certApi } from '../../api/biz'

const route = useRoute()
const activeTab = ref(route.query.tab === 'records' ? 'records' : 'print')

// ===== 候选 / 预览 =====
const loading = ref(false)
const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const keyword = ref('')
const certFilter = ref(route.query.cert_type || '')
const selectedRows = ref([])
const currentRow = ref(null)

const today = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })

const previewRows = computed(() => {
  if (selectedRows.value.length) return selectedRows.value
  return currentRow.value ? [currentRow.value] : []
})

// ===== 发证台账 =====
const records = ref([])
const recTotal = ref(0)
const recPage = ref(1)
const recPageSize = ref(20)
const recLoading = ref(false)
const recKeyword = ref('')
const recCertType = ref('')
const recStatus = ref('')
const recordsLoaded = ref(false)

function certText(t) {
  return t === 'CERT_TRAIN' ? '培训证' : t === 'CERT_HEALTH' ? '健康证' : t || '—'
}
function maskId(no) {
  if (!no) return '—'
  const s = String(no)
  return s.length >= 10 ? `${s.slice(0, 6)}********${s.slice(-4)}` : s
}

async function loadCandidates() {
  loading.value = true
  try {
    const data = await certApi.candidates({
      page: page.value,
      page_size: pageSize.value,
      cert_type: certFilter.value || undefined,
      keyword: keyword.value.trim() || undefined,
    })
    list.value = data.list || []
    total.value = data.total || 0
    const qReg = route.query.reg_id ? Number(route.query.reg_id) : null
    if (qReg) {
      const hit = list.value.find((x) => x.reg_id === qReg)
      if (hit) {
        currentRow.value = hit
        await nextTick()
        document.querySelector('.print-area')?.scrollIntoView({ behavior: 'instant', block: 'start' })
      }
    }
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function onSearch() {
  page.value = 1
  loadCandidates()
}
function onFilterChange() {
  page.value = 1
  selectedRows.value = []
  currentRow.value = null
  loadCandidates()
}
function onPageChange(p) {
  page.value = p
  loadCandidates()
}
function onSelectionChange(rows) {
  selectedRows.value = rows
}
function onRowClick(row) {
  currentRow.value = row
}
function previewOne(row) {
  currentRow.value = row
  ElMessage.success(`已载入 ${row.person_name} 的证件预览`)
  setTimeout(() => {
    document.querySelector('.print-area')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, 80)
}

function doPrint() {
  if (!previewRows.value.length) {
    ElMessage.warning('请先选择或预览证件')
    return
  }
  setTimeout(() => window.print(), 120)
}

// ===== 正式发证 =====
async function issueOne(row) {
  try {
    await ElMessageBox.confirm(
      `确认为「${row.person_name}」（${row.reg_no}）签发${row.cert_type_name || '健康证'}？预览证号 ${row.cert_no_preview}；正式证号由系统按规则生成，签发后登记状态转为「已发证」。`,
      '单张发证确认',
      { confirmButtonText: '确认发证', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  try {
    const res = await certApi.issue({ reg_id: row.reg_id })
    ElMessage.success(`发证成功：${res.cert_no}`)
    await loadCandidates()
    if (recordsLoaded.value) loadRecords()
  } catch {
    /* 拦截器已提示 */
  }
}

async function issueBatch() {
  if (!selectedRows.value.length) {
    ElMessage.warning('请先勾选要发证的人员')
    return
  }
  const names = selectedRows.value.map((r) => r.person_name).join('、')
  try {
    await ElMessageBox.confirm(
      `将对勾选的 ${selectedRows.value.length} 名合格人员批量发证：${names}。正式证号由系统按规则生成，逐张独立事务，失败单会列明原因。`,
      '批量发证确认',
      { confirmButtonText: '确认批量发证', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  try {
    const res = await certApi.issueBatch({ reg_ids: selectedRows.value.map((r) => r.reg_id) })
    if (res.failed_count) {
      ElMessageBox.alert(
        `成功 ${res.success_count} 张，失败 ${res.failed_count} 张。` +
          res.failed.map((f) => `登记单 ${f.reg_id}：${f.reason}`).join('；'),
        '批量发证结果',
        { type: res.success_count ? 'warning' : 'error' },
      )
    } else {
      ElMessage.success(`批量发证成功 ${res.success_count} 张`)
    }
    selectedRows.value = []
    await loadCandidates()
    if (recordsLoaded.value) loadRecords()
  } catch {
    /* 拦截器已提示 */
  }
}

// ===== 台账 =====
async function loadRecords() {
  recLoading.value = true
  try {
    const data = await certApi.records({
      page: recPage.value,
      page_size: recPageSize.value,
      cert_type: recCertType.value || undefined,
      status: recStatus.value || undefined,
      keyword: recKeyword.value.trim() || undefined,
    })
    records.value = data.list || []
    recTotal.value = data.total || 0
    recordsLoaded.value = true
  } catch {
    /* 拦截器已提示 */
  } finally {
    recLoading.value = false
  }
}
function onTabChange(name) {
  if (name === 'records' && !recordsLoaded.value) loadRecords()
}
function onRecSearch() {
  recPage.value = 1
  loadRecords()
}
function onRecPage(p) {
  recPage.value = p
  loadRecords()
}
async function printRecord(row) {
  try {
    const res = await certApi.markPrint(row.cert_id)
    ElMessage.success(`已记录第 ${res.print_count} 次打印`)
    loadRecords()
  } catch {
    /* 拦截器已提示 */
  }
}

onMounted(() => {
  loadCandidates()
  if (activeTab.value === 'records') loadRecords()
})
</script>

<style scoped>
.cert-page { padding: 4px 2px 30px; }
.cert-tabs { margin-top: 2px; }

/* 工具条 */
.toolbar {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  background: var(--c-card-bg, #fff); border: 1px solid var(--c-line, #e6e2d8);
  border-radius: 14px; padding: 14px 18px; margin-bottom: 16px;
  box-shadow: 0 4px 18px rgba(31, 42, 36, 0.05);
}
.tb-title { font-size: 17px; font-weight: 700; color: var(--c-primary-deep, #0f5132); letter-spacing: 1px; }
.tb-sub { font-size: 12px; color: var(--c-muted, #8a938d); margin-top: 3px; }
.tb-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.kw-input { width: 230px; }

/* 候选面板 */
.panel {
  background: var(--c-card-bg, #fff); border: 1px solid var(--c-line, #e6e2d8);
  border-radius: 14px; padding: 14px 16px 8px; margin-bottom: 20px;
  box-shadow: 0 4px 18px rgba(31, 42, 36, 0.05);
}
.panel-head { display: flex; align-items: baseline; gap: 12px; margin-bottom: 10px; }
.panel-title { font-size: 15px; font-weight: 700; color: var(--c-ink, #1f2a24); }
.panel-tip { font-size: 12px; color: var(--c-muted, #8a938d); }
.pager { display: flex; justify-content: flex-end; padding: 10px 0 8px; }
.rec-toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 4px 0 12px; }
.cert-no-issued { font-family: Consolas, monospace; font-weight: 700; color: #0f5132; letter-spacing: 0.5px; }
.muted { color: #9aa39c; font-size: 12px; }

/* 预览区 */
.print-area { display: flex; flex-direction: column; align-items: center; gap: 22px; }
.empty-tip {
  width: 100%; text-align: center; color: #9aa39c; padding: 46px 0;
  background: var(--c-card-bg, #fff); border: 1px dashed #c9d4cd; border-radius: 14px;
  display: flex; flex-direction: column; align-items: center; gap: 12px; font-size: 13px;
}
.cert-print-page {
  width: 210mm; min-height: 297mm; background: #ece9e2; border-radius: 6px;
  padding: 16mm 14mm; box-shadow: 0 10px 34px rgba(31, 42, 36, 0.14);
  display: flex; flex-direction: column; align-items: center;
}
.page-top { width: 100%; display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; font-size: 12px; color: #6b756e; }
.page-note { margin-top: 18px; width: 100%; font-size: 10.5px; color: #7c857e; line-height: 1.9; text-align: center; }

/* 证件卡片（横版，屏幕放大展示） */
.cert-card {
  position: relative; width: 150mm; min-height: 92mm; background: #fdfefd;
  border: 2px solid #0f5132; border-radius: 10px; padding: 7mm 8mm 6mm;
  color: #1f2a24; box-shadow: inset 0 0 0 1px rgba(184, 153, 90, 0.35);
  display: flex; flex-direction: column; overflow: hidden;
}
.cert-card.is-train { border-color: #1e4d6b; box-shadow: inset 0 0 0 1px rgba(184, 153, 90, 0.35); }
.cert-card::before {
  content: ''; position: absolute; right: -30mm; top: -30mm; width: 70mm; height: 70mm;
  border-radius: 50%; background: radial-gradient(circle, rgba(15, 81, 50, 0.06), transparent 70%);
}
.cc-head { text-align: center; border-bottom: 1.5px solid #0f5132; padding-bottom: 4mm; margin-bottom: 5mm; }
.is-train .cc-head { border-bottom-color: #1e4d6b; }
.cc-org { font-size: 12px; letter-spacing: 3px; color: #5a6b62; font-weight: 600; }
.cc-title { font-size: 21px; font-weight: 800; letter-spacing: 6px; color: #0f5132; margin: 2mm 0 1mm; font-family: "STSong", "SimSun", serif; }
.is-train .cc-title { color: #1e4d6b; }
.cc-en { font-size: 8.5px; letter-spacing: 2px; color: #8a7a4f; }

.cc-body { display: flex; gap: 6mm; align-items: stretch; }
.cc-photo {
  width: 26mm; height: 34mm; flex-shrink: 0; border: 1px solid #b9c6bf; border-radius: 4px;
  background: repeating-linear-gradient(45deg, #f2f5f3, #f2f5f3 6px, #e9efec 6px, #e9efec 12px);
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;
  color: #9aa8a0; font-size: 9px;
}
.cc-info { flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 2.6mm; }
.cc-row { display: flex; align-items: baseline; gap: 3mm; font-size: 11.5px; white-space: nowrap; }
.cc-row .k { color: #6b756e; width: 20mm; flex-shrink: 0; text-align: justify; text-align-last: justify; }
.cc-row .v { color: #1f2a24; }
.cc-row .v.wide { flex: 1; overflow: hidden; text-overflow: ellipsis; }
.cc-row .v.strong { font-weight: 700; font-size: 13px; }
.cc-row .v.pass { color: #0f5132; font-weight: 800; letter-spacing: 2px; }
.is-train .cc-row .v.pass { color: #1e4d6b; }
.cc-row .cert-no { font-family: "Consolas", monospace; font-weight: 700; color: #0f5132; letter-spacing: 1px; }
.is-train .cc-row .cert-no { color: #1e4d6b; }

.cc-qr { width: 24mm; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2mm; }
.qr-box {
  width: 20mm; height: 20mm; border: 1.5px solid #33503f; border-radius: 3px;
  display: flex; align-items: center; justify-content: center;
  background:
    linear-gradient(90deg, #1f2a24 25%, transparent 25%) 0 0/4mm 4mm,
    linear-gradient(#1f2a24 25%, transparent 25%) 0 0/4mm 4mm,
    #fff;
  color: #33503f; font-weight: 800; font-size: 12px; letter-spacing: 1px;
}
.qr-txt { font-size: 8.5px; color: #7c857e; }

.cc-foot { margin-top: auto; padding-top: 4mm; display: flex; align-items: flex-end; justify-content: space-between; }
.cc-seal {
  width: 20mm; height: 20mm; border: 2px solid rgba(192, 57, 43, 0.75); border-radius: 50%;
  color: rgba(192, 57, 43, 0.8); font-size: 8.5px; font-weight: 700; line-height: 1.5;
  display: flex; align-items: center; justify-content: center; text-align: center;
  transform: rotate(-12deg); background: rgba(255, 255, 255, 0.4);
}
.cc-issue { font-size: 10px; color: #44504a; }
.cc-preview-tag {
  position: absolute; top: 3mm; right: 4mm; font-size: 8.5px; color: #b8860b;
  background: #fbf3dd; border: 1px solid #e3cf94; border-radius: 3px; padding: 1px 6px;
}

/* 打印 */
@media print {
  .cert-page { padding: 0; }
  .no-print { display: none !important; }
  body * { visibility: hidden; }
  .print-area, .print-area * { visibility: visible; }
  .print-area { position: absolute; left: 0; top: 0; width: 100%; display: block; }
  .cert-print-page {
    width: 100%; min-height: auto; background: #fff; box-shadow: none; border-radius: 0;
    padding: 8mm 10mm; margin: 0; page-break-after: always;
  }
  .cert-print-page:last-child { page-break-after: auto; }
  .cert-card { width: 100%; min-height: 88mm; }
}
</style>
