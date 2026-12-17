<template>
  <CrudPage
    title="行政区域"
    :api="regionsApi"
    :columns="columns"
    :fields="fields"
    search-placeholder="区域编码 / 名称"
  />
</template>

<script setup>
import CrudPage from '../../components/CrudPage.vue'
import { regionsApi } from '../../api/baseData'

const columns = [
  { prop: 'region_code', label: '区域编码', width: 130 },
  { prop: 'region_name', label: '区域名称', minWidth: 170 },
  { prop: 'parent_code', label: '上级编码', width: 110, align: 'center' },
  { prop: 'level_no', label: '层级', width: 80, align: 'center' },
  { prop: 'sort_no', label: '排序', width: 80, align: 'center' },
  {
    prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag',
    options: [
      { value: 1, label: '启用', type: 'success' },
      { value: 0, label: '停用', type: 'danger' },
    ],
  },
]

const fields = [
  { prop: 'region_code', label: '区域编码', required: true, placeholder: '如 610100' },
  { prop: 'region_name', label: '区域名称', required: true, placeholder: '如 西安市' },
  { prop: 'parent_code', label: '上级编码', placeholder: '如 610000（省级留空）' },
  { prop: 'level_no', label: '层级', type: 'number', default: 1 },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
]
</script>
