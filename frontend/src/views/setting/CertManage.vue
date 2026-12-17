<template>
  <div class="cert-page">
    <el-tabs v-model="active" class="data-tabs">
      <el-tab-pane label="证类（健康证 / 培训证）" name="type">
        <CrudPage
          v-if="active === 'type'"
          title="证类"
          :api="certTypesApi"
          :columns="typeColumns"
          :fields="typeFields"
          search-placeholder="证类编码 / 名称"
        />
      </el-tab-pane>
      <el-tab-pane label="证号规则" name="rule">
        <CrudPage
          v-if="active === 'rule'"
          title="证号规则"
          :api="certNoRulesApi"
          :columns="ruleColumns"
          :fields="ruleFields"
          search-placeholder="规则编码 / 名称 / 前缀"
        />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import CrudPage from '../../components/CrudPage.vue'
import { certTypesApi, certNoRulesApi, templatesApi } from '../../api/baseData'

const route = useRoute()
const active = ref(route.query.tab === 'rule' ? 'rule' : 'type')
const ruleOptions = ref([])
const templateOptions = ref([])

onMounted(async () => {
  try {
    const [rules, tpls] = await Promise.all([
      certNoRulesApi.list({ page: 1, page_size: 200 }),
      templatesApi.list({ page: 1, page_size: 200 }),
    ])
    ruleOptions.value = (rules.list || rules || []).map((r) => ({ value: r.id, label: r.rule_name }))
    templateOptions.value = (tpls.list || tpls || []).map((t) => ({ value: t.id, label: t.template_name }))
  } catch (e) {
    /* 拦截器已提示 */
  }
})

const statusOptions = [
  { value: 1, label: '启用', type: 'success' },
  { value: 0, label: '停用', type: 'danger' },
]
const resetOptions = [
  { value: 'DAY', label: '按日重置' },
  { value: 'MONTH', label: '按月重置' },
  { value: 'YEAR', label: '按年重置' },
  { value: 'NEVER', label: '不重置' },
]

const typeColumns = [
  { prop: 'cert_type_code', label: '证类编码', width: 150 },
  { prop: 'cert_type_name', label: '证类名称', minWidth: 140 },
  { prop: 'valid_months', label: '有效期(月)', width: 100, align: 'center' },
  { prop: 'no_rule_id', label: '证号规则', width: 140, type: 'tag', options: ruleOptions },
  { prop: 'template_id', label: '打印模板', width: 140, type: 'tag', options: templateOptions },
  { prop: 'sort_no', label: '排序', width: 80, align: 'center' },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]
const typeFields = [
  { prop: 'cert_type_code', label: '证类编码', required: true, placeholder: '如 CERT_HEALTH' },
  { prop: 'cert_type_name', label: '证类名称', required: true, placeholder: '如 健康证' },
  { prop: 'valid_months', label: '有效期(月)', type: 'number', default: 12 },
  { prop: 'no_rule_id', label: '证号规则', type: 'select', options: ruleOptions },
  { prop: 'template_id', label: '打印模板', type: 'select', options: templateOptions },
  { prop: 'sort_no', label: '排序', type: 'number', default: 0 },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
]

const ruleColumns = [
  { prop: 'rule_code', label: '规则编码', width: 140 },
  { prop: 'rule_name', label: '规则名称', minWidth: 150 },
  { prop: 'prefix', label: '前缀', width: 90, align: 'center' },
  { prop: 'date_pattern', label: '日期格式', width: 120, align: 'center' },
  { prop: 'seq_length', label: '序号位数', width: 90, align: 'center' },
  { prop: 'seq_reset', label: '重置周期', width: 100, align: 'center' },
  { prop: 'sample', label: '编号示例', minWidth: 170 },
  { prop: 'status', label: '状态', width: 90, align: 'center', type: 'tag', options: statusOptions },
]
const ruleFields = [
  { prop: 'rule_code', label: '规则编码', required: true, placeholder: '如 RULE_JK' },
  { prop: 'rule_name', label: '规则名称', required: true },
  { prop: 'prefix', label: '编号前缀', placeholder: '如 JK' },
  { prop: 'date_pattern', label: '日期格式', placeholder: '如 yyyyMMdd', default: 'yyyyMMdd' },
  { prop: 'seq_length', label: '序号位数', type: 'number', default: 4 },
  { prop: 'seq_reset', label: '重置周期', type: 'select', options: resetOptions, default: 'DAY' },
  { prop: 'sample', label: '编号示例', placeholder: '如 JK202612160001' },
  { prop: 'status', label: '状态', type: 'switch', default: 1 },
]
</script>

<style scoped>
.data-tabs :deep(.el-tabs__header) { margin-bottom: 14px; }
.data-tabs :deep(.el-tabs__item) { font-size: 15px; font-weight: 600; }
</style>
