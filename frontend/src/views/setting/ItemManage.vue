<template>
  <CrudPage
    title="体检项目"
    :api="examItemsApi"
    :columns="columns"
    :fields="fields"
    search-placeholder="项目编码 / 名称"
  />
</template>

<script setup>
import { onMounted, ref } from 'vue'
import CrudPage from '../../components/CrudPage.vue'
import { examItemsApi } from '../../api/baseData'
import { getDepts } from '../../api/system'

const deptOptions = ref([])
onMounted(async () => {
  try {
    const data = await getDepts()
    deptOptions.value = (data || []).map((d) => ({ value: d.id, label: d.dept_name }))
  } catch (e) { /* ignore */ }
})

const resultTypeOptions = [
  { value: 'TEXT', label: '文本描述', type: 'info' },
  { value: 'NUMERIC', label: '数值', type: 'success' },
  { value: 'OPTION', label: '选项', type: 'warning' },
]
const statusOptions = [
  { value: 1, label: '启用', type: 'success' },
  { value: 0, label: '停用', type: 'danger' },
]

const columns = [
  { prop: 'item_code', label: '项目编码', width: 110 },
  { prop: 'item_name', label: '项目名称', minWidth: 210 },
  { prop: 'dept_id', label: '执行科室', width: 130, type: 'tag', options: deptOptions },
  { prop: 'result_type', label: '结果类型', width: 110, type: 'tag', options: resultTypeOptions },
  { prop: 'unit', label: '单位', width: 100, align: 'center' },
  { prop: 'ref_min', label: '参考下限', width: 100, align: 'right' },
  { prop: 'ref_max', label: '参考上限', width: 100, align: 'right' },
  { prop: 'sort_no', label: '排序', width: 80, align: 'center' },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]

const fields = [
  { prop: 'item_code', label: '项目编码', required: true, placeholder: '如 XM001' },
  { prop: 'item_name', label: '项目名称', required: true },
  { prop: 'dept_id', label: '执行科室', type: 'select', options: deptOptions },
  { prop: 'result_type', label: '结果类型', type: 'select', options: resultTypeOptions, default: 'TEXT' },
  { prop: 'unit', label: '单位', placeholder: '如 U/L、10^9/L' },
  { prop: 'ref_min', label: '参考下限', type: 'number', step: 0.01 },
  { prop: 'ref_max', label: '参考上限', type: 'number', step: 0.01 },
  { prop: 'option_json', label: '选项配置', type: 'textarea', placeholder: '选项型项目的可选项 JSON，如 ["正常","异常"]' },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
]
</script>
