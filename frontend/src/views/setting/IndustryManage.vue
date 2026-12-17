<template>
  <div class="industry-page">
    <el-tabs v-model="active" class="data-tabs">
      <el-tab-pane label="行业类别" name="industry">
        <CrudPage
          v-if="active === 'industry'"
          title="行业类别"
          :api="industriesApi"
          :columns="indColumns"
          :fields="indFields"
          search-placeholder="行业编码 / 名称"
        />
      </el-tab-pane>
      <el-tab-pane label="工种" name="job">
        <CrudPage
          v-if="active === 'job'"
          title="工种"
          :api="jobsApi"
          :columns="jobColumns"
          :fields="jobFields"
          search-placeholder="工种编码 / 名称"
        />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import CrudPage from '../../components/CrudPage.vue'
import { industriesApi, jobsApi } from '../../api/baseData'

const route = useRoute()
const active = ref(route.query.tab === 'job' ? 'job' : 'industry')
const industryOptions = ref([])

onMounted(async () => {
  try {
    const data = await industriesApi.list({ page: 1, page_size: 200 })
    const rows = data.list || data || []
    industryOptions.value = rows.map((i) => ({ value: i.industry_code, label: i.industry_name }))
  } catch (e) {
    /* 拦截器已提示 */
  }
})

const statusOptions = [
  { value: 1, label: '启用', type: 'success' },
  { value: 0, label: '停用', type: 'danger' },
]

const indColumns = [
  { prop: 'industry_code', label: '行业编码', width: 130 },
  { prop: 'industry_name', label: '行业名称', minWidth: 220 },
  { prop: 'sort_no', label: '排序', width: 90, align: 'center' },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]
const indFields = [
  { prop: 'industry_code', label: '行业编码', required: true, placeholder: '如 C / F / H' },
  { prop: 'industry_name', label: '行业名称', required: true },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
]

const jobColumns = [
  { prop: 'job_code', label: '工种编码', width: 120 },
  { prop: 'job_name', label: '工种名称', minWidth: 180 },
  { prop: 'industry_code', label: '所属行业', width: 180, type: 'tag', options: industryOptions },
  { prop: 'sort_no', label: '排序', width: 90, align: 'center' },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]
const jobFields = [
  { prop: 'job_code', label: '工种编码', required: true, placeholder: '如 J001' },
  { prop: 'job_name', label: '工种名称', required: true },
  { prop: 'industry_code', label: '所属行业', type: 'select', options: industryOptions },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
]
</script>

<style scoped>
.data-tabs :deep(.el-tabs__header) { margin-bottom: 14px; }
.data-tabs :deep(.el-tabs__item) { font-size: 15px; font-weight: 600; }
</style>
