<template>
  <div class="triage-page">
    <div class="k-card table-card">
      <el-tabs v-model="activeTab" class="biz-tabs" @tab-change="onTabChange">
        <!-- 待分检登记 -->
        <el-tab-pane label="待分检登记" name="pending">
          <div class="toolbar">
            <el-input v-model="pendingQuery.keyword" placeholder="登记号 / 姓名" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadPending" @clear="loadPending" />
            <el-button type="primary" :icon="Search" @click="loadPending">查询</el-button>
            <el-button :icon="Refresh" @click="loadPending">刷新</el-button>
            <span class="toolbar-tip">已收费登记单，执行分检后按套餐项目生成各科室指引单</span>
          </div>
          <el-table :data="pendingList" v-loading="pendingLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column prop="gender" label="性别" width="64" align="center" />
            <el-table-column prop="exam_type_text" label="体检类型" width="140" />
            <el-table-column prop="package_name" label="套餐" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ row.package_name || '未选套餐' }}</template>
            </el-table-column>
            <el-table-column prop="unit_name" label="单位" min-width="130" show-overflow-tooltip>
              <template #default="{ row }">{{ row.unit_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="收费时间" width="158">
              <template #default="{ row }">{{ fmt(row.charge_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="130" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" :icon="Promotion" :loading="assigningId === row.id" @click="onAssign(row)">执行分检</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无待分检登记（需先完成收费）" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, prev, pager, next" :total="pendingTotal" :current-page="pendingPage" :page-size="pendingPageSize" @current-change="onPendingPage" />
          </div>
        </el-tab-pane>

        <!-- 科室叫号队列 -->
        <el-tab-pane label="科室叫号队列" name="queue">
          <div class="toolbar">
            <el-select v-model="queueQuery.dept_id" placeholder="选择科室" clearable class="filter-select" @change="loadOrders">
              <el-option v-for="d in deptOptions" :key="d.id" :label="d.dept_name" :value="d.id" />
            </el-select>
            <el-select v-model="queueQuery.status" placeholder="指引状态" clearable class="filter-select" @change="loadOrders">
              <el-option label="待检" value="PENDING" />
              <el-option label="已检" value="DONE" />
              <el-option label="跳过" value="SKIP" />
            </el-select>
            <el-input v-model="queueQuery.keyword" placeholder="登记号 / 姓名 / 项目" clearable class="search-input" :prefix-icon="Search" @keyup.enter="loadOrders" @clear="loadOrders" />
            <el-button type="primary" :icon="Search" @click="loadOrders">查询</el-button>
            <el-button :icon="Refresh" @click="loadOrders">刷新</el-button>
            <el-button type="success" plain @click="goExam">前往科室录入</el-button>
          </div>
          <el-table :data="orderList" v-loading="orderLoading" stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column prop="reg_no" label="登记号" width="150" />
            <el-table-column prop="person_name" label="姓名" width="90" />
            <el-table-column prop="gender" label="性别" width="64" align="center" />
            <el-table-column prop="dept_name" label="检查科室" width="140" />
            <el-table-column prop="item_name" label="检查项目" min-width="180" />
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="orderTagType(row.status)">{{ orderStatusText(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="分检时间" width="158">
              <template #default="{ row }">{{ fmt(row.assign_at) }}</template>
            </el-table-column>
            <template #empty><el-empty description="暂无指引单，请先在「待分检登记」执行分检" :image-size="90" /></template>
          </el-table>
          <div class="pager">
            <el-pagination background layout="total, sizes, prev, pager, next" :total="orderTotal" :current-page="orderPage" :page-size="orderPageSize" :page-sizes="[50,100,200]" @current-change="onOrderPage" @size-change="onOrderSize" />
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Promotion, Refresh, Search } from '@element-plus/icons-vue'
import { examApi, regApi } from '../../api/biz'
import { getDepts } from '../../api/system'

const route = useRoute()
const router = useRouter()

const activeTab = ref('pending')

const pendingLoading = ref(false)
const pendingList = ref([])
const pendingTotal = ref(0)
const pendingPage = ref(1)
const pendingPageSize = ref(20)
const pendingQuery = reactive({ keyword: '' })
const assigningId = ref(null)

const orderLoading = ref(false)
const orderList = ref([])
const orderTotal = ref(0)
const orderPage = ref(1)
const orderPageSize = ref(50)
const queueQuery = reactive({ dept_id: null, status: 'PENDING', keyword: '', reg_id: null })
const deptOptions = ref([])

function fmt(v) { return v ? String(v).replace('T', ' ').slice(0, 16) : '—' }
function orderTagType(s) { return { PENDING: 'info', DONE: 'success', SKIP: 'warning' }[s] || 'info' }
function orderStatusText(s) { return { PENDING: '待检', DONE: '已检', SKIP: '跳过' }[s] || s }

async function loadPending() {
  pendingLoading.value = true
  try {
    const data = await regApi.list({ page: pendingPage.value, page_size: pendingPageSize.value, status: 'CHARGED', keyword: pendingQuery.keyword || undefined })
    pendingList.value = data.list || []
    pendingTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { pendingLoading.value = false }
}
function onPendingPage(p) { pendingPage.value = p; loadPending() }

async function loadOrders() {
  orderLoading.value = true
  try {
    const data = await examApi.orders({
      page: orderPage.value, page_size: orderPageSize.value,
      dept_id: queueQuery.dept_id || undefined,
      status: queueQuery.status || undefined,
      keyword: queueQuery.keyword || undefined,
      reg_id: queueQuery.reg_id || undefined,
    })
    orderList.value = data.list || []
    orderTotal.value = data.total || 0
  } catch (e) { /* ignore */ } finally { orderLoading.value = false }
}
function onOrderPage(p) { orderPage.value = p; loadOrders() }
function onOrderSize(s) { orderPageSize.value = s; orderPage.value = 1; loadOrders() }

function onTabChange(name) {
  if (name === 'pending') loadPending()
  else loadOrders()
}

async function onAssign(row) {
  assigningId.value = row.id
  try {
    const res = await regApi.assign(row.id)
    ElMessage.success(`分检成功，已生成 ${res.order_count} 条科室指引单`)
    loadPending()
  } catch (e) { /* 拦截器已提示 */ } finally { assigningId.value = null }
}

function goExam() {
  router.push({ path: '/business/exam', query: queueQuery.dept_id ? { dept_id: queueQuery.dept_id } : {} })
}

onMounted(async () => {
  try { deptOptions.value = (await getDepts()) || [] } catch (e) { /* ignore */ }
  if (route.query.tab === 'queue' || route.query.reg_id) activeTab.value = 'queue'
  if (route.query.dept_id) queueQuery.dept_id = Number(route.query.dept_id)
  if (route.query.status !== undefined) queueQuery.status = String(route.query.status)
  if (route.query.reg_id) queueQuery.reg_id = Number(route.query.reg_id)
  loadPending()
  loadOrders()
})
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.biz-tabs { padding: 4px 18px 0; }
.toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 6px 0 14px; }
.search-input { width: 230px; }
.filter-select { width: 150px; }
.toolbar-tip { color: var(--el-text-color-secondary); font-size: 12px; margin-left: 4px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
</style>
