<template>
  <div class="charge-page">
    <div class="k-card table-card">
      <el-tabs v-model="activeTab" class="biz-tabs" @tab-change="onTabChange">
        <!-- 待收费登记 -->
        <el-tab-pane label="待收费登记" name="pending">
          <div class="toolbar">
            <el-input v-model="pendingQuery.keyword" placeholder="登记号 / 姓名 / 身份证" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadPending" @clear="loadPending" />
            <el-button type="primary" :icon="Search" @click="loadPending">查询</el-button>
            <el-button :icon="Refresh" @click="loadPending">刷新</el-button>
            <span class="toolbar-tip">已登记但未收费的体检单，收费后进入分检环节</span>
          </div>
          <el-table :data="pendingList" v-loading="pendingLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column prop="gender" label="性别" width="64" align="center" />
            <el-table-column prop="id_card_no" label="身份证号" width="170" />
            <el-table-column prop="exam_type_text" label="体检类型" width="140" />
            <el-table-column prop="package_name" label="套餐" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ row.package_name || '未选套餐' }}</template>
            </el-table-column>
            <el-table-column label="套餐价" width="100" align="right">
              <template #default="{ row }">{{ row.package_price != null ? '¥' + Number(row.package_price).toFixed(2) : '—' }}</template>
            </el-table-column>
            <el-table-column prop="unit_name" label="单位" min-width="130" show-overflow-tooltip>
              <template #default="{ row }">{{ row.unit_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="登记时间" width="158">
              <template #default="{ row }">{{ fmt(row.register_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="120" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" :icon="Wallet" @click="openCharge(row)">收费</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无待收费登记" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, prev, pager, next" :total="pendingTotal" :current-page="pendingPage" :page-size="pendingPageSize" @current-change="onPendingPage" />
          </div>
        </el-tab-pane>

        <!-- 收费记录 -->
        <el-tab-pane label="收费记录" name="records">
          <div class="toolbar">
            <el-input v-model="recordQuery.keyword" placeholder="收费单号 / 登记号 / 姓名" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadRecords" @clear="loadRecords" />
            <el-select v-model="recordQuery.status" placeholder="状态" clearable class="filter-select" @change="loadRecords">
              <el-option label="已收费" value="PAID" />
              <el-option label="已退费" value="REFUNDED" />
            </el-select>
            <el-button type="primary" :icon="Search" @click="loadRecords">查询</el-button>
            <el-button :icon="Refresh" @click="loadRecords">刷新</el-button>
          </div>
          <el-table :data="recordList" v-loading="recordLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="charge_no" label="收费单号" width="160" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column label="应收" width="100" align="right">
              <template #default="{ row }">¥{{ Number(row.total_amount).toFixed(2) }}</template>
            </el-table-column>
            <el-table-column label="实收" width="100" align="right">
              <template #default="{ row }"><span class="money">¥{{ Number(row.paid_amount).toFixed(2) }}</span></template>
            </el-table-column>
            <el-table-column prop="pay_type" label="支付方式" width="100" align="center" />
            <el-table-column prop="invoice_no" label="发票号" width="130">
              <template #default="{ row }">{{ row.invoice_no || '—' }}</template>
            </el-table-column>
            <el-table-column label="收费时间" width="158">
              <template #default="{ row }">{{ fmt(row.charge_at) }}</template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'PAID' ? 'success' : 'info'">{{ row.status === 'PAID' ? '已收费' : '已退费' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" :icon="View" @click="openDetail(row)">详情</el-button>
                <el-button v-if="row.status === 'PAID'" link type="danger" @click="onRefund(row)">退费</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无收费记录" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, sizes, prev, pager, next" :total="recordTotal" :current-page="recordPage" :page-size="recordPageSize" :page-sizes="[10,20,50]" @current-change="onRecordPage" @size-change="onRecordSize" />
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 收费弹窗 -->
    <el-dialog v-model="chargeVisible" title="体检收费" width="820px" top="6vh" destroy-on-close>
      <div v-if="currentReg" class="charge-head">
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="登记号">{{ currentReg.reg_no }}</el-descriptions-item>
          <el-descriptions-item label="姓名">{{ currentReg.person_name }}</el-descriptions-item>
          <el-descriptions-item label="套餐">{{ currentReg.package_name || '未选套餐' }}</el-descriptions-item>
        </el-descriptions>
      </div>

      <div class="form-section-title">收费项目明细</div>
      <el-table :data="chargeForm.items" size="small" border>
        <el-table-column label="体检项目" min-width="220">
          <template #default="{ row }">
            <el-select v-model="row.exam_item_id" filterable placeholder="选择项目（可留空按套餐价）" class="full" @change="(v) => onPickItem(row, v)">
              <el-option v-for="it in examItemOptions" :key="it.id" :label="`${it.item_name}（¥${it.price}）`" :value="it.id" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="数量" width="110">
          <template #default="{ row }"><el-input-number v-model="row.qty" :min="1" :precision="0" :controls="false" size="small" class="full" /></template>
        </el-table-column>
        <el-table-column label="单价" width="130">
          <template #default="{ row }"><el-input-number v-model="row.price" :min="0" :precision="2" :controls="false" size="small" class="full" /></template>
        </el-table-column>
        <el-table-column label="金额" width="110" align="right">
          <template #default="{ row }">¥{{ ((row.qty || 0) * (row.price || 0)).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="70" align="center">
          <template #default="{ $index }"><el-button link type="danger" :icon="Delete" @click="chargeForm.items.splice($index, 1)" /></template>
        </el-table-column>
      </el-table>
      <el-button size="small" :icon="Plus" class="add-item-btn" @click="addItemRow">添加明细行</el-button>
      <div class="tip-line">不添加明细时，系统按登记单所选套餐价格收取；添加明细后以明细合计为准。</div>

      <div class="charge-summary">
        <div class="sum-row"><span>应收合计</span><b>¥{{ totalAmount.toFixed(2) }}</b></div>
        <div class="sum-row">
          <span>优惠减免</span>
          <el-input-number v-model="chargeForm.discount" :min="0" :precision="2" :controls="false" size="small" class="discount-input" />
        </div>
        <div class="sum-row total"><span>实收金额</span><b class="paid">¥{{ paidAmount.toFixed(2) }}</b></div>
      </div>

      <el-row :gutter="16" class="pay-row">
        <el-col :span="8">
          <el-form-item label="支付方式" label-width="84px">
            <el-select v-model="chargeForm.pay_type" class="full">
              <el-option label="现金" value="现金" />
              <el-option label="微信" value="微信" />
              <el-option label="支付宝" value="支付宝" />
              <el-option label="银行卡" value="银行卡" />
              <el-option label="对公转账" value="对公转账" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="8">
          <el-form-item label="发票号" label-width="84px">
            <el-input v-model="chargeForm.invoice_no" placeholder="可选" />
          </el-form-item>
        </el-col>
      </el-row>

      <template #footer>
        <el-button @click="chargeVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCharge">确认收费</el-button>
      </template>
    </el-dialog>

    <!-- 收费详情 -->
    <el-drawer v-model="detailVisible" title="收费单详情" size="560px" destroy-on-close>
      <div v-if="chargeDetail">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="收费单号">{{ chargeDetail.charge_no }}</el-descriptions-item>
          <el-descriptions-item label="登记号">{{ chargeDetail.reg_no }}</el-descriptions-item>
          <el-descriptions-item label="姓名">{{ chargeDetail.person_name }}</el-descriptions-item>
          <el-descriptions-item label="身份证">{{ chargeDetail.id_card_no }}</el-descriptions-item>
          <el-descriptions-item label="应收">¥{{ Number(chargeDetail.total_amount).toFixed(2) }}</el-descriptions-item>
          <el-descriptions-item label="实收">¥{{ Number(chargeDetail.paid_amount).toFixed(2) }}</el-descriptions-item>
          <el-descriptions-item label="优惠">¥{{ Number(chargeDetail.discount || 0).toFixed(2) }}</el-descriptions-item>
          <el-descriptions-item label="支付方式">{{ chargeDetail.pay_type }}</el-descriptions-item>
          <el-descriptions-item label="发票号">{{ chargeDetail.invoice_no || '—' }}</el-descriptions-item>
          <el-descriptions-item label="收费时间">{{ fmt(chargeDetail.charge_at) }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag size="small" :type="chargeDetail.status === 'PAID' ? 'success' : 'info'">{{ chargeDetail.status === 'PAID' ? '已收费' : '已退费' }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item v-if="chargeDetail.refund_reason" label="退费原因" :span="2">{{ chargeDetail.refund_reason }}</el-descriptions-item>
        </el-descriptions>
        <div class="form-section-title">收费明细</div>
        <el-table :data="chargeDetail.items || []" size="small" border>
          <el-table-column prop="item_name" label="项目" min-width="180" />
          <el-table-column prop="qty" label="数量" width="80" align="center" />
          <el-table-column prop="price" label="单价" width="100" align="right" />
          <el-table-column prop="amount" label="金额" width="110" align="right" />
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Refresh, Search, View, Wallet } from '@element-plus/icons-vue'
import { chargeApi, regApi } from '../../api/biz'
import { examItemsApi } from '../../api/baseData'

const route = useRoute()
const activeTab = ref('pending')

const pendingLoading = ref(false)
const pendingList = ref([])
const pendingTotal = ref(0)
const pendingPage = ref(1)
const pendingPageSize = ref(20)
const pendingQuery = reactive({ keyword: '' })

const recordLoading = ref(false)
const recordList = ref([])
const recordTotal = ref(0)
const recordPage = ref(1)
const recordPageSize = ref(20)
const recordQuery = reactive({ keyword: '', status: '' })

const examItemOptions = ref([])

const chargeVisible = ref(false)
const saving = ref(false)
const currentReg = ref(null)
const chargeForm = reactive({ pay_type: '现金', discount: 0, invoice_no: '', items: [] })

const detailVisible = ref(false)
const chargeDetail = ref(null)

const totalAmount = computed(() => {
  if (chargeForm.items.length) {
    return chargeForm.items.reduce((s, it) => s + (Number(it.qty) || 0) * (Number(it.price) || 0), 0)
  }
  return Number(currentReg.value?.package_price || 0)
})
const paidAmount = computed(() => Math.max(0, totalAmount.value - (Number(chargeForm.discount) || 0)))

function fmt(v) { return v ? String(v).replace('T', ' ').slice(0, 16) : '—' }

async function loadPending() {
  pendingLoading.value = true
  try {
    const data = await regApi.list({ page: pendingPage.value, page_size: pendingPageSize.value, status: 'REGISTERED', keyword: pendingQuery.keyword || undefined })
    pendingList.value = data.list || []
    pendingTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { pendingLoading.value = false }
}
function onPendingPage(p) { pendingPage.value = p; loadPending() }

async function loadRecords() {
  recordLoading.value = true
  try {
    const data = await chargeApi.list({ page: recordPage.value, page_size: recordPageSize.value, keyword: recordQuery.keyword || undefined, status: recordQuery.status || undefined })
    recordList.value = data.list || []
    recordTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { recordLoading.value = false }
}
function onRecordPage(p) { recordPage.value = p; loadRecords() }
function onRecordSize(s) { recordPageSize.value = s; recordPage.value = 1; loadRecords() }

function onTabChange(name) {
  if (name === 'pending') loadPending()
  else loadRecords()
}

async function loadExamItems() {
  try {
    const d = await examItemsApi.list({ page: 1, page_size: 500 })
    examItemOptions.value = d.list || []
  } catch (e) { /* ignore */ }
}

function openCharge(row) {
  currentReg.value = row
  Object.assign(chargeForm, { pay_type: '现金', discount: 0, invoice_no: '', items: [] })
  chargeVisible.value = true
}
function addItemRow() {
  chargeForm.items.push({ exam_item_id: null, item_name: '', qty: 1, price: 0, dept_id: null })
}
function onPickItem(row, id) {
  const it = examItemOptions.value.find((x) => x.id === id)
  if (it) {
    row.item_name = it.item_name
    row.price = Number(it.price || 0)
    row.dept_id = it.dept_id
  }
}
async function submitCharge() {
  if (!currentReg.value) return
  saving.value = true
  try {
    const payload = {
      pay_type: chargeForm.pay_type,
      discount: Number(chargeForm.discount || 0),
      paid_amount: paidAmount.value,
      invoice_no: chargeForm.invoice_no || null,
      items: chargeForm.items
        .filter((it) => it.item_name)
        .map((it) => ({ exam_item_id: it.exam_item_id, item_name: it.item_name, qty: it.qty, price: it.price, dept_id: it.dept_id })),
    }
    const res = await regApi.charge(currentReg.value.id, payload)
    ElMessage.success(`收费成功，收费单号 ${res.charge_no}，实收 ¥${Number(res.paid).toFixed(2)}`)
    chargeVisible.value = false
    loadPending()
    if (activeTab.value === 'records') loadRecords()
  } catch (e) { /* 拦截器已提示 */ } finally { saving.value = false }
}

async function openDetail(row) {
  try {
    chargeDetail.value = await chargeApi.get(row.id)
    detailVisible.value = true
  } catch (e) { /* ignore */ }
}
async function onRefund(row) {
  try {
    const { value } = await ElMessageBox.prompt(`确认对收费单「${row.charge_no}」退费？请填写退费原因。`, '收费退费', {
      confirmButtonText: '确认退费', cancelButtonText: '取消', inputType: 'textarea', inputPlaceholder: '退费原因（可选）',
    })
    await chargeApi.refund(row.id, { reason: value || null })
    ElMessage.success('退费成功')
    loadRecords()
  } catch (e) { /* 取消或失败 */ }
}

onMounted(() => {
  loadExamItems()
  if (route.query.tab === 'records') {
    activeTab.value = 'records'
    loadRecords()
  } else {
    loadPending()
  }
})
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.biz-tabs { padding: 4px 18px 0; }
.toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 6px 0 14px; }
.search-input { width: 230px; }
.filter-select { width: 130px; }
.toolbar-tip { color: var(--el-text-color-secondary); font-size: 12px; margin-left: 4px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
.money { font-weight: 700; color: var(--el-color-danger); }
.charge-head { margin-bottom: 14px; }
.form-section-title { font-size: 13px; font-weight: 700; margin: 16px 0 10px; padding-left: 9px; border-left: 3px solid var(--el-color-primary); }
.add-item-btn { margin-top: 10px; }
.tip-line { font-size: 12px; color: var(--el-text-color-secondary); margin-top: 8px; }
.charge-summary { margin: 18px 0 8px; padding: 14px 18px; background: var(--el-fill-color-light); border-radius: 8px; }
.sum-row { display: flex; justify-content: space-between; align-items: center; padding: 5px 0; font-size: 14px; }
.sum-row.total { border-top: 1px dashed var(--el-border-color); margin-top: 6px; padding-top: 10px; font-size: 15px; }
.sum-row .paid { color: var(--el-color-danger); font-size: 20px; }
.discount-input { width: 140px; }
.pay-row { margin-top: 6px; }
.full { width: 100%; }
</style>
