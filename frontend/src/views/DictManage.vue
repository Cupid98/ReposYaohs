<template>
  <div class="dict-page">
    <!-- 22 个字典分类标签 -->
    <div class="k-card type-bar">
      <div class="type-tabs">
        <button
          v-for="t in types"
          :key="t.type_code"
          class="type-tab"
          :class="{ active: t.type_code === activeType }"
          @click="switchType(t.type_code)"
        >
          {{ t.type_name }}<span v-if="t.item_count !== '' && t.item_count != null" class="tab-count">({{ t.item_count }})</span>
        </button>
      </div>
    </div>

    <!-- 字典项表格 -->
    <div class="k-card table-card">
      <div class="k-card-header">
        <span class="k-card-title">{{ activeTypeName }}</span>
        <div class="header-actions">
          <el-input
            v-model="keyword"
            placeholder="输入代码 / 名称 / 拼音码查询"
            clearable
            class="search-input"
            :prefix-icon="Search"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <el-button type="primary" :icon="Search" @click="onSearch">查询</el-button>
          <el-button type="primary" :icon="Plus" @click="openCreate">增加</el-button>
        </div>
      </div>

      <el-table :data="pagedList" v-loading="loading" stripe class="dict-table">
        <el-table-column type="index" label="序号" width="70" align="center" />
        <el-table-column prop="item_code" label="代码" width="120" />
        <el-table-column prop="pinyin_code" label="拼音码" width="140" />
        <el-table-column prop="item_name" label="代码名称" min-width="180" />
        <el-table-column prop="sort_no" label="排序" width="90" align="center" />
        <el-table-column label="默认" width="90" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.is_default === 1" type="success" effect="light" round>默认</el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="作废" width="90" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.is_disabled === 1" type="danger" effect="light" round>已作废</el-tag>
            <span v-else class="muted">正常</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">修改</el-button>
            <el-button link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无字典项" :image-size="90" />
        </template>
      </el-table>

      <div class="pager">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next, jumper"
          :total="total"
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          @current-change="onPageChange"
          @size-change="onSizeChange"
        />
      </div>
    </div>

    <!-- 新增 / 编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editingId ? '修改字典项' : '新增字典项'" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="92px">
        <el-form-item label="所属分类">
          <el-input :model-value="activeTypeName" disabled />
        </el-form-item>
        <el-form-item label="代码" prop="item_code">
          <el-input v-model="form.item_code" placeholder="如 1、ES、FHKZ" />
        </el-form-item>
        <el-form-item label="拼音码" prop="pinyin_code">
          <el-input v-model="form.pinyin_code" placeholder="如 HMJ、FHKZ" />
        </el-form-item>
        <el-form-item label="代码名称" prop="item_name">
          <el-input v-model="form.item_name" placeholder="如 防护口罩" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort_no" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item label="默认项">
          <el-switch v-model="form.is_default" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="作废">
          <el-switch v-model="form.is_disabled" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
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
import {
  getDictTypes, getDictItems, createDictItem, updateDictItem, deleteDictItem,
} from '../api/dict'

/* ---------------- 演示数据（库未就绪时兜底，恢复后走真实 API） ---------------- */
const MOCK_TYPES = [
  ['FEE_TYPE', '费别', 1], ['GENDER', '性别', 2], ['NATION', '民族', 3], ['MARRIAGE', '婚姻', 4],
  ['PROVINCE', '省级', 5], ['CITY', '市级', 6], ['COUNTY', '县级', 7], ['ID_TYPE', '证件类型', 8],
  ['PROJECT_TYPE', '项目类型', 9], ['EXAM_TYPE', '体检类型', 10], ['EXAM_SOURCE', '体检来源', 11],
  ['GUIDE_CATEGORY', '指引单分类', 12], ['SAMPLE_TYPE', '样本类型', 13], ['TUBE_TYPE', '试管类型', 14],
  ['COMBO_CATEGORY', '组合分类', 15], ['ITEM_CATEGORY', '项目分类', 16], ['FEE_CATEGORY', '费用分类', 17],
  ['BODY_PART', '项目部位', 18], ['ON_DUTY_STATUS', '在岗状态', 19], ['CONTACT_FACTOR', '接触因素', 20],
  ['PROTECTION_MEASURE', '防护措施', 21], ['JOB_TYPE', '岗位工种', 22],
].map(([type_code, type_name, sort_no]) => ({ type_code, type_name, sort_no, item_count: '' }))

const MOCK_ITEMS = [
  { type_code: 'GENDER', item_code: '1', pinyin_code: 'NAN', item_name: '男', sort_no: 1, is_default: 1, is_disabled: 0 },
  { type_code: 'GENDER', item_code: '2', pinyin_code: 'NV', item_name: '女', sort_no: 2, is_default: 0, is_disabled: 0 },
  { type_code: 'FEE_TYPE', item_code: '1', pinyin_code: 'ZF', item_name: '自费', sort_no: 1, is_default: 1, is_disabled: 0 },
  { type_code: 'FEE_TYPE', item_code: '2', pinyin_code: 'YB', item_name: '医保', sort_no: 2, is_default: 0, is_disabled: 0 },
  { type_code: 'FEE_TYPE', item_code: '3', pinyin_code: 'GF', item_name: '公费', sort_no: 3, is_default: 0, is_disabled: 0 },
  { type_code: 'FEE_TYPE', item_code: '4', pinyin_code: 'SYBX', item_name: '商业保险', sort_no: 4, is_default: 0, is_disabled: 0 },
  { type_code: 'MARRIAGE', item_code: '1', pinyin_code: 'WH', item_name: '未婚', sort_no: 1, is_default: 0, is_disabled: 0 },
  { type_code: 'MARRIAGE', item_code: '2', pinyin_code: 'YH', item_name: '已婚', sort_no: 2, is_default: 1, is_disabled: 0 },
  { type_code: 'MARRIAGE', item_code: '3', pinyin_code: 'LY', item_name: '离异', sort_no: 3, is_default: 0, is_disabled: 0 },
  { type_code: 'MARRIAGE', item_code: '4', pinyin_code: 'SG', item_name: '丧偶', sort_no: 4, is_default: 0, is_disabled: 0 },
  { type_code: 'ID_TYPE', item_code: '1', pinyin_code: 'SFZ', item_name: '居民身份证', sort_no: 1, is_default: 1, is_disabled: 0 },
  { type_code: 'ID_TYPE', item_code: '2', pinyin_code: 'HZ', item_name: '护照', sort_no: 2, is_default: 0, is_disabled: 0 },
  { type_code: 'EXAM_TYPE', item_code: '1', pinyin_code: 'GR', item_name: '个人体检', sort_no: 1, is_default: 0, is_disabled: 0 },
  { type_code: 'EXAM_TYPE', item_code: '2', pinyin_code: 'TT', item_name: '团体体检', sort_no: 2, is_default: 0, is_disabled: 0 },
  { type_code: 'EXAM_TYPE', item_code: '3', pinyin_code: 'RZ', item_name: '入职体检', sort_no: 3, is_default: 0, is_disabled: 0 },
  { type_code: 'EXAM_TYPE', item_code: '4', pinyin_code: 'JK', item_name: '健康体检', sort_no: 4, is_default: 0, is_disabled: 0 },
  { type_code: 'EXAM_TYPE', item_code: '5', pinyin_code: 'NX', item_name: '女性关爱', sort_no: 5, is_default: 0, is_disabled: 0 },
  { type_code: 'EXAM_TYPE', item_code: '6', pinyin_code: 'GD', item_name: '高端尊享', sort_no: 6, is_default: 0, is_disabled: 0 },
  ...[
    ['1', 'ES', '耳塞', 1], ['2', 'EZ', '耳罩', 2], ['3', 'HMJ', '护目镜', 3], ['4', 'FHF', '防护服', 4],
    ['5', 'FHKZ', '防护口罩', 5], ['6', 'FHMZ', '防护面罩', 6], ['7', 'FDMZ', '防毒面罩', 7], ['8', 'ZYSHXQ', '正压式呼吸器', 8],
  ].map(([item_code, pinyin_code, item_name, sort_no]) => ({
    type_code: 'PROTECTION_MEASURE', item_code, pinyin_code, item_name, sort_no, is_default: 0, is_disabled: 0,
  })),
]

/* ---------------- 状态 ---------------- */
const types = ref([])
const activeType = ref('PROTECTION_MEASURE')
const activeTypeName = computed(() => types.value.find((t) => t.type_code === activeType.value)?.type_name || '数字字典')
const keyword = ref('')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const loading = ref(false)
const demoMode = ref(false)
const serverList = ref([])
const mockStore = ref([...MOCK_ITEMS])

const dialogVisible = ref(false)
const saving = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({ item_code: '', pinyin_code: '', item_name: '', sort_no: 0, is_default: 0, is_disabled: 0, remark: '' })
const rules = {
  item_code: [{ required: true, message: '请输入代码', trigger: 'blur' }],
  item_name: [{ required: true, message: '请输入代码名称', trigger: 'blur' }],
}

const filteredMock = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return mockStore.value
    .filter((i) => i.type_code === activeType.value)
    .filter((i) => !kw || [i.item_code, i.item_name, i.pinyin_code].some((v) => String(v || '').toLowerCase().includes(kw)))
    .sort((a, b) => a.sort_no - b.sort_no)
})

const pagedList = computed(() => {
  if (!demoMode.value) return serverList.value
  const start = (page.value - 1) * pageSize.value
  return filteredMock.value.slice(start, start + pageSize.value)
})

/* ---------------- 数据加载 ---------------- */
async function loadTypes() {
  try {
    const data = await getDictTypes()
    types.value = data?.length ? data : MOCK_TYPES
  } catch {
    types.value = MOCK_TYPES
    demoMode.value = true
  }
}

async function loadItems() {
  loading.value = true
  try {
    const data = await getDictItems({ type_code: activeType.value, keyword: keyword.value || undefined, page: page.value, page_size: pageSize.value })
    serverList.value = data.list || []
    total.value = data.total || 0
    demoMode.value = false
  } catch {
    demoMode.value = true
    total.value = filteredMock.value.length
  } finally {
    loading.value = false
  }
}

function switchType(code) {
  activeType.value = code
  page.value = 1
  keyword.value = ''
  loadItems()
}

function onSearch() { page.value = 1; loadItems() }
function onPageChange(p) { page.value = p; loadItems() }
function onSizeChange(size) { pageSize.value = size; page.value = 1; loadItems() }

/* ---------------- 增删改 ---------------- */
function resetForm() {
  Object.assign(form, { item_code: '', pinyin_code: '', item_name: '', sort_no: 0, is_default: 0, is_disabled: 0, remark: '' })
}

function openCreate() {
  editingId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id ?? null
  Object.assign(form, {
    item_code: row.item_code, pinyin_code: row.pinyin_code, item_name: row.item_name,
    sort_no: row.sort_no ?? 0, is_default: row.is_default ?? 0, is_disabled: row.is_disabled ?? 0, remark: row.remark || '',
  })
  dialogVisible.value = true
}

async function onSave() {
  await formRef.value.validate()
  saving.value = true
  const payload = { type_code: activeType.value, ...form }
  try {
    if (demoMode.value) {
      if (editingId.value) {
        const idx = mockStore.value.findIndex((i) => i.id === editingId.value)
        if (idx > -1) mockStore.value[idx] = { ...mockStore.value[idx], ...payload }
      } else {
        mockStore.value.push({ id: Date.now(), ...payload })
      }
      ElMessage.success('已在演示数据中保存（数据库恢复后持久化）')
    } else if (editingId.value) {
      await updateDictItem(editingId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await createDictItem(payload)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    loadItems()
  } catch (e) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

async function onDelete(row) {
  await ElMessageBox.confirm(`确认删除字典项「${row.item_name}」？`, '删除确认', { type: 'warning' })
  if (demoMode.value) {
    mockStore.value = mockStore.value.filter((i) => i.id !== row.id)
    ElMessage.success('已在演示数据中删除')
    loadItems()
  } else {
    await deleteDictItem(row.id)
    ElMessage.success('删除成功')
    loadItems()
  }
}

onMounted(async () => {
  await loadTypes()
  await loadItems()
})
</script>

<style scoped>
.type-bar { padding: 14px 18px; margin-bottom: 16px; }
.type-tabs { display: flex; flex-wrap: wrap; gap: 8px; }
.type-tab {
  border: 1px solid var(--c-line); background: var(--c-surface); color: var(--c-muted);
  padding: 7px 14px; border-radius: 999px; font-size: 13px; cursor: pointer;
  transition: all .18s ease; font-family: var(--font-sans);
}
.type-tab:hover { border-color: var(--c-primary-soft); color: var(--c-primary); }
.type-tab.active {
  background: linear-gradient(135deg, var(--c-primary), var(--c-primary-deep));
  color: #f3ead6; border-color: var(--c-primary);
  box-shadow: 0 6px 14px rgba(30,77,63,0.25);
}
.tab-count { opacity: .75; font-size: 12px; }

.table-card { padding-bottom: 16px; }
.header-actions { display: flex; align-items: center; gap: 10px; }
.search-input { width: 240px; }
.dict-table { margin-top: 14px; }
.muted { color: var(--c-muted); font-size: 12px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
</style>
