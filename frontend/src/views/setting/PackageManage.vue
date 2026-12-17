<template>
  <CrudPage
    title="体检套餐"
    :api="packagesApi"
    :columns="columns"
    :fields="fields"
    search-placeholder="套餐编码 / 名称"
  />
</template>

<script setup>
import { onMounted, ref } from 'vue'
import CrudPage from '../../components/CrudPage.vue'
import { packagesApi, templatesApi } from '../../api/baseData'

const templateOptions = ref([])
onMounted(async () => {
  try {
    const data = await templatesApi.list({ page: 1, page_size: 200 })
    templateOptions.value = (data.list || data || []).map((t) => ({ value: t.id, label: t.template_name }))
  } catch (e) { /* ignore */ }
})

const examTypeOptions = [
  { value: 'PRACTITIONER', label: '从业人员体检', type: 'success' },
  { value: 'GENERAL', label: '入职体检', type: 'primary' },
  { value: 'OCCUPATIONAL', label: '职业健康体检', type: 'warning' },
  { value: 'COMMON', label: '通用体检', type: 'info' },
]
const statusOptions = [
  { value: 1, label: '启用', type: 'success' },
  { value: 0, label: '停用', type: 'danger' },
]

const columns = [
  { prop: 'package_code', label: '套餐编码', width: 150 },
  { prop: 'package_name', label: '套餐名称', minWidth: 210 },
  { prop: 'exam_type', label: '体检类型', width: 140, type: 'tag', options: examTypeOptions },
  { prop: 'price', label: '价格(元)', width: 110, align: 'right' },
  { prop: 'template_id', label: '报告模板', width: 140, type: 'tag', options: templateOptions },
  { prop: 'sort_no', label: '排序', width: 80, align: 'center' },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]

const fields = [
  { prop: 'package_code', label: '套餐编码', required: true, placeholder: '如 PKG_PRACT' },
  { prop: 'package_name', label: '套餐名称', required: true },
  { prop: 'exam_type', label: '体检类型', type: 'select', options: examTypeOptions, default: 'GENERAL' },
  { prop: 'price', label: '价格(元)', type: 'number', step: 0.01, min: 0, default: 0 },
  { prop: 'template_id', label: '报告模板', type: 'select', options: templateOptions },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
  { prop: 'remark', label: '备注', type: 'textarea' },
]
</script>
