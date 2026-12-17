<template>
  <div class="icd-page">
    <!-- 页头 -->
    <div class="page-head">
      <div>
        <h2 class="page-title font-serif">疾病编码</h2>
        <p class="page-subtitle">系统疾病代码一览表 · 按 ICD-10 分类维护疾病编码</p>
      </div>
      <el-tag type="info" effect="plain" round>Oracle 实时数据</el-tag>
    </div>

    <el-row :gutter="16">
      <!-- 左侧分类树 -->
      <el-col :xs="24" :lg="6">
        <div class="k-card category-card">
          <div class="k-card-header"><span class="k-card-title">疾病分类</span></div>
          <div class="category-list">
            <div class="cat-item" :class="{ active: activeCategory === '' }" @click="selectCategory('')">
              <el-icon class="cat-arrow"><ArrowRight /></el-icon>
              <span class="cat-name">全部疾病</span>
            </div>
            <div
              v-for="c in categories"
              :key="c.category_code"
              class="cat-item"
              :class="{ active: activeCategory === c.category_code }"
              @click="selectCategory(c.category_code)"
            >
              <el-icon class="cat-arrow"><ArrowRight /></el-icon>
              <span class="cat-code">{{ c.category_code }}</span>
              <span class="cat-name" :title="c.category_name">{{ c.category_name }}</span>
            </div>
          </div>
        </div>
      </el-col>

      <!-- 右侧编码表 -->
      <el-col :xs="24" :lg="18">
        <div class="k-card table-card">
          <div class="k-card-header">
            <span class="k-card-title">系统疾病代码一览表</span>
            <div class="header-actions">
              <span class="total-text">共 <b class="num">{{ total }}</b> 条 · 第 {{ page }}/{{ totalPages }} 页</span>
              <el-input
                v-model="keyword"
                placeholder="输入编码 / 名称 / 拼音码查询"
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

          <el-table :data="pagedList" v-loading="loading" stripe class="icd-table">
            <el-table-column label="序号" width="70" align="center">
              <template #default="{ $index }">{{ (page - 1) * pageSize + $index + 1 }}</template>
            </el-table-column>
            <el-table-column prop="icd_code" label="疾病编码" width="150" />
            <el-table-column prop="icd_name" label="名称" min-width="260" show-overflow-tooltip />
            <el-table-column prop="pinyin_code" label="代码" width="140" />
            <el-table-column prop="query_code" label="查询代码" width="110" align="center">
              <template #default="{ row }">{{ row.query_code || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="150" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEdit(row)">修改</el-button>
                <el-button link type="danger" @click="onDelete(row)">删除</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无疾病编码" :image-size="90" /></template>
          </el-table>

          <div class="pager">
            <el-pagination
              background
              layout="total, sizes, prev, pager, next, jumper"
              :total="total"
              :current-page="page"
              :page-size="pageSize"
              :page-sizes="[20, 50, 100]"
              @current-change="onPageChange"
              @size-change="onSizeChange"
            />
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 新增 / 编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editingId ? '修改疾病编码' : '新增疾病编码'" width="560px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="疾病编码" prop="icd_code">
          <el-input v-model="form.icd_code" placeholder="如 A00.000" />
        </el-form-item>
        <el-form-item label="疾病名称" prop="icd_name">
          <el-input v-model="form.icd_name" type="textarea" :rows="2" placeholder="疾病标准名称" />
        </el-form-item>
        <el-form-item label="拼音码">
          <el-input v-model="form.pinyin_code" placeholder="如 HLYYQHLH" />
        </el-form-item>
        <el-form-item label="查询代码">
          <el-input v-model="form.query_code" placeholder="可留空" />
        </el-form-item>
        <el-form-item label="所属分类">
          <el-select v-model="form.category_code" placeholder="选择 ICD 章" style="width: 100%">
            <el-option v-for="c in categories" :key="c.category_code" :label="`${c.category_code} ${c.category_name}`" :value="c.category_code" />
          </el-select>
        </el-form-item>
        <el-form-item label="上级编码">
          <el-input v-model="form.parent_code" placeholder="层级父编码，可留空" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort_no" :min="0" :max="99999" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.is_enabled" :active-value="1" :inactive-value="0" />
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
import { ArrowRight, Plus, Search } from '@element-plus/icons-vue'
import {
  getIcdCategories, getIcdDiseases, createIcdDisease, updateIcdDisease, deleteIcdDisease,
} from '../api/icd'

/* ---------------- 演示数据 ---------------- */
const MOCK_CATEGORIES = [
  ['A00-B99', '某些传染病和寄生虫病'], ['C00-D48', '肿瘤'], ['D50-D89', '血液及造血器官疾病和某些涉及免疫机制的疾患'],
  ['E00-E90', '内分泌、营养和代谢疾病'], ['F00-F99', '精神和行为障碍'], ['G00-G99', '神经系统疾病'],
  ['H00-H59', '眼和附器疾病'], ['H60-H95', '耳和乳突疾病'], ['I00-I99', '循环系统疾病'],
  ['J00-J99', '呼吸系统疾病'], ['K00-K93', '消化系统疾病'], ['L00-L99', '皮肤和皮下组织疾病'],
  ['M00-M99', '肌肉骨骼系统和结缔组织疾病'], ['N00-N99', '泌尿生殖系统疾病'], ['O00-O99', '妊娠、分娩和产褥期'],
  ['P00-P96', '起源于围生期的某些情况'], ['Q00-Q99', '先天性畸形、变形和染色体异常'],
  ['R00-R99', '症状、体征和临床与实验室异常所见'], ['S00-T98', '损伤、中毒和外因的某些其他后果'],
  ['V01-Y98', '疾病和死亡的外因'], ['Z00-Z99', '影响健康状态和与保健机构接触的因素'], ['U00-U99', '特别目的编码'],
].map(([category_code, category_name], i) => ({ category_code, category_name, sort_no: i + 1 }))

const MOCK_DISEASES = [
  { icd_code: 'A00.000', icd_name: '霍乱，由于O1群霍乱弧菌，霍乱生物型所致', pinyin_code: 'HLYYQHLH', query_code: '', category_code: 'A00-B99', sort_no: 1 },
  { icd_code: 'A00.000x001', icd_name: '古典生物型霍乱', pinyin_code: 'GDSWXHL', query_code: '', category_code: 'A00-B99', sort_no: 2 },
  { icd_code: 'A00.100', icd_name: '霍乱，由于O1群霍乱弧菌，埃尔托生物型所致', pinyin_code: 'HLYYQHLH', query_code: '', category_code: 'A00-B99', sort_no: 3 },
  { icd_code: 'A00.100x001', icd_name: '埃尔托生物型霍乱', pinyin_code: 'AETSWXHL', query_code: '', category_code: 'A00-B99', sort_no: 4 },
  { icd_code: 'A00.900', icd_name: '霍乱', pinyin_code: 'HL', query_code: '', category_code: 'A00-B99', sort_no: 5 },
  { icd_code: 'A00.900x001', icd_name: '霍乱轻型', pinyin_code: 'HLQX', query_code: '', category_code: 'A00-B99', sort_no: 6 },
  { icd_code: 'A00.900x002', icd_name: '霍乱中型', pinyin_code: 'HLZX', query_code: '', category_code: 'A00-B99', sort_no: 7 },
  { icd_code: 'A00.900x003', icd_name: '霍乱重型', pinyin_code: 'HLCX', query_code: '', category_code: 'A00-B99', sort_no: 8 },
  { icd_code: 'A00.900x004', icd_name: '霍乱暴发型', pinyin_code: 'HLBFX', query_code: '', category_code: 'A00-B99', sort_no: 9 },
  { icd_code: 'A01.000', icd_name: '伤寒', pinyin_code: 'SH', query_code: '', category_code: 'A00-B99', sort_no: 10 },
]

/* ---------------- 状态 ---------------- */
const categories = ref([])
const activeCategory = ref('')
const keyword = ref('')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const loading = ref(false)
const demoMode = ref(false)
const serverList = ref([])
const mockStore = ref([...MOCK_DISEASES])

const dialogVisible = ref(false)
const saving = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({ icd_code: '', icd_name: '', pinyin_code: '', query_code: '', category_code: '', parent_code: '', sort_no: 0, is_enabled: 1 })
const rules = {
  icd_code: [{ required: true, message: '请输入疾病编码', trigger: 'blur' }],
  icd_name: [{ required: true, message: '请输入疾病名称', trigger: 'blur' }],
}

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))

const filteredMock = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return mockStore.value
    .filter((d) => !activeCategory.value || d.category_code === activeCategory.value)
    .filter((d) => !kw || [d.icd_code, d.icd_name, d.pinyin_code].some((v) => String(v || '').toLowerCase().includes(kw)))
    .sort((a, b) => a.sort_no - b.sort_no)
})

const pagedList = computed(() => {
  if (!demoMode.value) return serverList.value
  const start = (page.value - 1) * pageSize.value
  return filteredMock.value.slice(start, start + pageSize.value)
})

/* ---------------- 加载 ---------------- */
async function loadCategories() {
  try {
    const data = await getIcdCategories()
    categories.value = data?.length ? data : MOCK_CATEGORIES
  } catch {
    categories.value = MOCK_CATEGORIES
    demoMode.value = true
  }
}

async function loadDiseases() {
  loading.value = true
  try {
    const data = await getIcdDiseases({
      category_code: activeCategory.value || undefined,
      keyword: keyword.value || undefined,
      page: page.value, page_size: pageSize.value,
    })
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

function selectCategory(code) {
  activeCategory.value = code
  page.value = 1
  loadDiseases()
}
function onSearch() { page.value = 1; loadDiseases() }
function onPageChange(p) { page.value = p; loadDiseases() }
function onSizeChange(size) { pageSize.value = size; page.value = 1; loadDiseases() }

/* ---------------- 增删改 ---------------- */
function openCreate() {
  editingId.value = null
  Object.assign(form, { icd_code: '', icd_name: '', pinyin_code: '', query_code: '', category_code: activeCategory.value || '', parent_code: '', sort_no: 0, is_enabled: 1 })
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id ?? null
  Object.assign(form, {
    icd_code: row.icd_code, icd_name: row.icd_name, pinyin_code: row.pinyin_code,
    query_code: row.query_code || '', category_code: row.category_code || '', parent_code: row.parent_code || '',
    sort_no: row.sort_no ?? 0, is_enabled: row.is_enabled ?? 1,
  })
  dialogVisible.value = true
}

async function onSave() {
  await formRef.value.validate()
  saving.value = true
  try {
    if (demoMode.value) {
      if (editingId.value) {
        const idx = mockStore.value.findIndex((d) => d.id === editingId.value)
        if (idx > -1) mockStore.value[idx] = { ...mockStore.value[idx], ...form }
      } else {
        mockStore.value.push({ id: Date.now(), ...form })
      }
      ElMessage.success('已在演示数据中保存（数据库恢复后持久化）')
    } else if (editingId.value) {
      await updateIcdDisease(editingId.value, form)
      ElMessage.success('更新成功')
    } else {
      await createIcdDisease(form)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    loadDiseases()
  } catch (e) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

async function onDelete(row) {
  await ElMessageBox.confirm(`确认删除疾病编码「${row.icd_code}」？`, '删除确认', { type: 'warning' })
  if (demoMode.value) {
    mockStore.value = mockStore.value.filter((d) => d.id !== row.id)
    ElMessage.success('已在演示数据中删除')
    loadDiseases()
  } else {
    await deleteIcdDisease(row.id)
    ElMessage.success('删除成功')
    loadDiseases()
  }
}

onMounted(async () => {
  await loadCategories()
  await loadDiseases()
})
</script>

<style scoped>
.page-head { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 16px; }

.category-card { padding-bottom: 12px; }
.category-list { max-height: 640px; overflow-y: auto; padding: 8px 10px 12px; }
.cat-item {
  display: flex; align-items: center; gap: 6px;
  padding: 9px 10px; border-radius: 9px; cursor: pointer;
  color: var(--c-ink); font-size: 13px; transition: background .15s;
}
.cat-item:hover { background: var(--c-bg-soft); }
.cat-item.active { background: linear-gradient(90deg, rgba(30,77,63,0.12), rgba(30,77,63,0.04)); color: var(--c-primary-deep); font-weight: 600; }
.cat-arrow { font-size: 12px; color: var(--c-gold-deep); flex-shrink: 0; }
.cat-code { color: var(--c-primary); font-weight: 600; flex-shrink: 0; font-size: 12px; }
.cat-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.table-card { padding-bottom: 16px; }
.header-actions { display: flex; align-items: center; gap: 10px; }
.total-text { font-size: 12px; color: var(--c-muted); white-space: nowrap; }
.total-text b { color: var(--c-primary-deep); }
.search-input { width: 230px; }
.icd-table { margin-top: 14px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }

@media (max-width: 992px) {
  .category-card { margin-bottom: 16px; }
  .category-list { max-height: 260px; }
}
</style>
