<template>
  <CrudPage
    title="科室维护"
    :api="deptApi"
    :columns="columns"
    :fields="fields"
    search-placeholder="科室编码 / 名称"
  />
</template>

<script setup>
import { onMounted, ref } from 'vue'
import CrudPage from '../../components/CrudPage.vue'
import { getDepts, createDept, updateDept, deleteDept, getUsers } from '../../api/system'

const userOptions = ref([])
onMounted(async () => {
  try {
    const data = await getUsers({ page: 1, page_size: 200 })
    userOptions.value = (data.list || []).map((u) => ({ value: u.id, label: u.real_name }))
  } catch (e) { /* ignore */ }
})

// 科室接口返回数组（不分页），CrudPage 已兼容数组模式
const deptApi = { list: getDepts, create: createDept, update: updateDept, remove: deleteDept }

const deptTypeOptions = [
  { value: 'CHECK', label: '检查科室', type: 'primary' },
  { value: 'FUNC', label: '功能 / 总检', type: 'warning' },
]
const statusOptions = [
  { value: 1, label: '启用', type: 'success' },
  { value: 0, label: '停用', type: 'danger' },
]

const columns = [
  { prop: 'dept_code', label: '科室编码', width: 110 },
  { prop: 'dept_name', label: '科室名称', minWidth: 150 },
  { prop: 'dept_type', label: '类型', width: 130, align: 'center', type: 'tag', options: deptTypeOptions },
  { prop: 'region_code', label: '管辖区域', width: 110, align: 'center' },
  { prop: 'leader_name', label: '负责人', width: 120 },
  { prop: 'sort_no', label: '排序', width: 80, align: 'center' },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]

const fields = [
  { prop: 'dept_code', label: '科室编码', required: true, placeholder: '如 D07' },
  { prop: 'dept_name', label: '科室名称', required: true },
  { prop: 'dept_type', label: '科室类型', type: 'select', options: deptTypeOptions, default: 'CHECK' },
  { prop: 'region_code', label: '管辖区域', placeholder: '区域编码，如 610100' },
  { prop: 'leader_id', label: '负责人', type: 'select', options: userOptions },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
  { prop: 'remark', label: '备注', type: 'textarea' },
]
</script>
