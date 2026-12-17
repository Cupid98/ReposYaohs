<template>
  <div class="crud-page">
    <div class="k-card table-card">
      <div class="k-card-header">
        <span class="k-card-title">{{ title }}</span>
        <div class="header-actions">
          <el-input
            v-model="keyword"
            :placeholder="searchPlaceholder || '输入关键字查询'"
            clearable
            class="search-input"
            :prefix-icon="Search"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <el-button type="primary" :icon="Search" @click="onSearch">查询</el-button>
          <el-button type="primary" :icon="Plus" @click="openCreate">新增</el-button>
        </div>
      </div>

      <el-table :data="pagedList" v-loading="loading" stripe class="crud-table">
        <el-table-column type="index" label="序号" width="64" align="center" />
        <el-table-column
          v-for="c in columns"
          :key="c.prop"
          :prop="c.prop"
          :label="c.label"
          :width="c.width"
          :min-width="c.minWidth || 120"
          :align="c.align || 'left'"
          :show-overflow-tooltip="c.tooltip !== false"
        >
          <template #default="{ row }">
            <el-tag v-if="c.type === 'tag'" :type="tagType(c, row)" effect="light" round>
              {{ tagLabel(c, row) }}
            </el-tag>
            <el-switch v-else-if="c.type === 'switch'" :model-value="row[c.prop] === 1" disabled />
            <span v-else-if="c.type === 'date'">{{ fmtDate(row[c.prop]) }}</span>
            <span v-else>{{ row[c.prop] ?? '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">修改</el-button>
            <el-button link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无数据" :image-size="90" />
        </template>
      </el-table>

      <div class="pager" v-if="total > pageSize">
        <el-pagination
          background
          layout="total, prev, pager, next"
          :total="total"
          :current-page="page"
          :page-size="pageSize"
          @current-change="onPageChange"
        />
      </div>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? `编辑${title}` : `新增${title}`"
      width="580px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="112px">
        <el-form-item v-for="f in fields" :key="f.prop" :label="f.label" :prop="f.prop">
          <el-input
            v-if="!f.type || f.type === 'text'"
            v-model="form[f.prop]"
            :placeholder="f.placeholder || `请输入${f.label}`"
          />
          <el-input-number
            v-else-if="f.type === 'number'"
            v-model="form[f.prop]"
            :min="f.min ?? 0"
            :max="f.max ?? 999999"
            :step="f.step || 1"
            controls-position="right"
            class="full"
          />
          <el-select
            v-else-if="f.type === 'select'"
            v-model="form[f.prop]"
            :placeholder="`请选择${f.label}`"
            clearable
            class="full"
          >
            <el-option v-for="o in optsOf(f)" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
          <el-switch
            v-else-if="f.type === 'switch'"
            v-model="form[f.prop]"
            :active-value="1"
            :inactive-value="0"
          />
          <el-input
            v-else-if="f.type === 'textarea'"
            v-model="form[f.prop]"
            type="textarea"
            :rows="3"
            :placeholder="f.placeholder || `请输入${f.label}`"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'

const props = defineProps({
  title: { type: String, required: true },
  api: { type: Object, required: true },
  columns: { type: Array, default: () => [] },
  fields: { type: Array, default: () => [] },
  searchPlaceholder: { type: String, default: '' },
  pageSize: { type: Number, default: 20 },
  extraQuery: { type: Object, default: () => ({}) },
})

const loading = ref(false)
const list = ref([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const arrayMode = ref(false)

const dialogVisible = ref(false)
const saving = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({})

const rules = computed(() => {
  const r = {}
  props.fields.forEach((f) => {
    if (f.required) r[f.prop] = [{ required: true, message: `请填写${f.label}`, trigger: 'blur' }]
  })
  return r
})

function optsOf(f) {
  const o = f.options
  if (Array.isArray(o)) return o
  if (o && o.value) return o.value
  return []
}
function tagLabel(c, row) {
  const o = optsOf(c).find((x) => x.value === row[c.prop])
  return o ? o.label : row[c.prop] ?? '—'
}
function tagType(c, row) {
  const o = optsOf(c).find((x) => x.value === row[c.prop])
  return o?.type || 'info'
}
function fmtDate(v) {
  return v ? String(v).replace('T', ' ').slice(0, 16) : '—'
}

const pagedList = computed(() => {
  if (!arrayMode.value) return list.value
  const start = (page.value - 1) * props.pageSize
  return list.value.slice(start, start + props.pageSize)
})

async function load() {
  loading.value = true
  try {
    const data = await props.api.list({
      page: page.value,
      page_size: props.pageSize,
      keyword: keyword.value || undefined,
      ...props.extraQuery,
    })
    if (Array.isArray(data)) {
      arrayMode.value = true
      list.value = data
      total.value = data.length
    } else {
      arrayMode.value = false
      list.value = data.list || []
      total.value = data.total || 0
    }
  } catch (e) {
    /* 错误提示由响应拦截器统一处理 */
  } finally {
    loading.value = false
  }
}

function onSearch() {
  page.value = 1
  load()
}
function onPageChange(p) {
  page.value = p
  if (!arrayMode.value) load()
}

function resetForm() {
  Object.keys(form).forEach((k) => delete form[k])
  props.fields.forEach((f) => {
    form[f.prop] =
      f.default !== undefined
        ? f.default
        : f.type === 'switch'
          ? 1
          : f.type === 'number'
            ? 0
            : ''
  })
}

function openCreate() {
  editingId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  resetForm()
  props.fields.forEach((f) => {
    form[f.prop] =
      row[f.prop] !== undefined && row[f.prop] !== null
        ? row[f.prop]
        : f.type === 'switch'
          ? 0
          : ''
  })
  dialogVisible.value = true
}

async function onSave() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = { ...form }
    if (editingId.value) {
      await props.api.update(editingId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await props.api.create(payload)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    load()
  } catch (e) {
    /* 校验或请求错误已提示 */
  } finally {
    saving.value = false
  }
}

async function onDelete(row) {
  await ElMessageBox.confirm(`确认删除该条「${props.title}」记录？删除后为逻辑删除，可由管理员恢复。`, '删除确认', {
    type: 'warning',
  })
  await props.api.remove(row.id)
  ElMessage.success('删除成功')
  load()
}

onMounted(load)
defineExpose({ load })
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.header-actions { display: flex; align-items: center; gap: 10px; }
.search-input { width: 240px; }
.crud-table { margin-top: 14px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
.full { width: 100%; }
</style>
