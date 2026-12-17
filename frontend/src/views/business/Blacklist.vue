<template>
  <div class="blacklist-page">
    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="6">
        <div class="stat-card stat-active">
          <div class="stat-num">{{ summary.active_total ?? 0 }}</div>
          <div class="stat-label">禁忌中</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-num">{{ summary.by_category?.INTESTINAL ?? 0 }}</div>
          <div class="stat-label">消化道传染病</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-num">{{ (summary.by_category?.HEPATITIS ?? 0) + (summary.by_category?.TUBERCULOSIS ?? 0) }}</div>
          <div class="stat-label">肝炎 / 肺结核</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-num">{{ summary.released_total ?? 0 }}</div>
          <div class="stat-label">已解除</div>
        </div>
      </el-col>
    </el-row>

    <el-card shadow="never" class="table-card">
      <!-- 筛选工具条 -->
      <div class="toolbar">
        <el-input
          v-model="query.keyword"
          placeholder="姓名 / 身份证 / 病种"
          clearable
          style="width: 230px"
          @keyup.enter="onSearch"
        />
        <el-select v-model="query.category" placeholder="禁忌类别" clearable style="width: 210px">
          <el-option v-for="(name, code) in CATEGORY_NAMES" :key="code" :label="name" :value="code" />
        </el-select>
        <el-select v-model="query.status" placeholder="状态" clearable style="width: 120px">
          <el-option label="禁忌中" value="ACTIVE" />
          <el-option label="已解除" value="RELEASED" />
          <el-option label="已撤销" value="REVOKED" />
        </el-select>
        <el-select v-model="query.source_type" placeholder="来源" clearable style="width: 120px">
          <el-option label="体检发现" value="EXAM" />
          <el-option label="总检报告" value="REPORT" />
          <el-option label="手工登记" value="MANUAL" />
        </el-select>
        <el-button type="primary" @click="onSearch">查询</el-button>
        <el-button @click="onReset">重置</el-button>
        <div class="toolbar-right">
          <el-button type="primary" :icon="Plus" @click="openCreate">新增登记</el-button>
        </div>
      </div>

      <el-table :data="list" v-loading="loading" border stripe style="width: 100%">
        <el-table-column type="index" label="#" width="46" />
        <el-table-column prop="name" label="姓名" width="80" />
        <el-table-column prop="gender" label="性别" width="56" />
        <el-table-column prop="id_card_no" label="身份证号" width="162" />
        <el-table-column label="禁忌类别" width="132">
          <template #default="{ row }">
            <el-tag size="small" :type="categoryTag(row.category)" effect="light">{{ categoryShort(row.category) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="disease_name" label="具体病种" min-width="140" show-overflow-tooltip />
        <el-table-column label="来源" width="92">
          <template #default="{ row }">
            <el-tag size="small" type="info" effect="plain">{{ row.source_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="82">
          <template #default="{ row }">
            <el-tag size="small" :type="statusTag(row.status)">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="found_date" label="发现日期" width="112" class-name="date-cell" />
        <el-table-column prop="release_date" label="解除日期" width="112" class-name="date-cell" />
        <el-table-column label="操作" width="168" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'ACTIVE'" link type="success" @click="onRelease(row)">解除</el-button>
            <el-button v-if="row.status === 'ACTIVE'" link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="onRemove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next, jumper"
          :total="total"
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          :page-sizes="[10, 20, 50]"
          @size-change="loadList"
          @current-change="loadList"
        />
      </div>
    </el-card>

    <!-- 新增 / 编辑对话框 -->
    <el-dialog
      v-model="dialog.visible"
      :title="dialog.isEdit ? '编辑禁忌登记' : '新增禁忌登记'"
      width="660px"
      @closed="onDialogClosed"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-form-item label="关联人员">
          <el-select
            v-model="form.person_id"
            filterable
            remote
            clearable
            reserve-keyword
            placeholder="输入姓名 / 身份证搜索人员档案（可选）"
            :remote-method="searchPersons"
            :loading="personLoading"
            style="width: 100%"
            @change="onPersonChange"
          >
            <el-option
              v-for="p in personOptions"
              :key="p.id"
              :label="`${p.name}（${p.id_card_no || '无身份证'}）`"
              :value="p.id"
            />
          </el-select>
          <div class="form-tip">不选则按下方手工信息登记；选择后姓名 / 性别 / 身份证以人员档案为准。</div>
        </el-form-item>

        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="姓名" prop="name">
              <el-input v-model="form.name" :disabled="!!form.person_id" placeholder="必填" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="性别">
              <el-input v-model="form.gender" :disabled="!!form.person_id" placeholder="男 / 女" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="身份证号">
          <el-input v-model="form.id_card_no" :disabled="!!form.person_id" placeholder="可选" />
        </el-form-item>

        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="禁忌类别" prop="category">
              <el-select v-model="form.category" placeholder="请选择" style="width: 100%">
                <el-option v-for="(name, code) in CATEGORY_NAMES" :key="code" :label="name" :value="code" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="来源类型">
              <el-select v-model="form.source_type" style="width: 100%">
                <el-option label="体检发现" value="EXAM" />
                <el-option label="总检报告" value="REPORT" />
                <el-option label="手工登记" value="MANUAL" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="具体病种" prop="disease_name">
          <el-select
            v-model="form.disease_name"
            filterable
            allow-create
            default-first-option
            :placeholder="form.category ? '选择或输入病种' : '请先选择禁忌类别'"
            style="width: 100%"
          >
            <el-option v-for="d in diseaseOptions" :key="d" :label="d" :value="d" />
          </el-select>
        </el-form-item>

        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="发现日期">
              <el-date-picker v-model="form.found_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSubmit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { blacklistApi, personApi } from '../../api/biz'

const CATEGORY_NAMES = {
  INTESTINAL: '消化道传染病（痢疾、伤寒副伤寒等）',
  HEPATITIS: '病毒性肝炎（甲肝、戊肝等）',
  TUBERCULOSIS: '活动性肺结核',
  SKIN: '化脓性或渗出性皮肤病',
  OTHER: '其他职业禁忌',
}

const CATEGORY_SHORT = {
  INTESTINAL: '消化道传染病',
  HEPATITIS: '病毒性肝炎',
  TUBERCULOSIS: '活动性肺结核',
  SKIN: '化脓性皮肤病',
  OTHER: '其他禁忌',
}

function categoryShort(code) {
  return CATEGORY_SHORT[code] || code
}

const DISEASE_PRESETS = {
  INTESTINAL: ['细菌性痢疾', '伤寒', '副伤寒', '感染性腹泻', '其他消化道传染病'],
  HEPATITIS: ['甲型病毒性肝炎', '戊型病毒性肝炎', '其他病毒性肝炎'],
  TUBERCULOSIS: ['活动性肺结核'],
  SKIN: ['化脓性皮肤病', '渗出性皮肤病', '其他活动性皮肤病'],
  OTHER: ['其他职业禁忌'],
}

const summary = ref({})
const list = ref([])
const total = ref(0)
const loading = ref(false)
const query = reactive({ page: 1, page_size: 20, keyword: '', category: '', status: '', source_type: '' })

const dialog = reactive({ visible: false, isEdit: false, id: null })
const formRef = ref()
const saving = ref(false)
const personLoading = ref(false)
const personOptions = ref([])

const emptyForm = () => ({
  person_id: null,
  name: '',
  gender: '',
  id_card_no: '',
  category: '',
  disease_name: '',
  source_type: 'MANUAL',
  reg_id: null,
  report_id: null,
  found_date: new Date().toISOString().slice(0, 10),
  remark: '',
})
const form = reactive(emptyForm())

const rules = {
  name: [{ required: true, message: '请填写姓名', trigger: 'blur' }],
  category: [{ required: true, message: '请选择禁忌类别', trigger: 'change' }],
  disease_name: [{ required: true, message: '请选择或输入具体病种', trigger: 'change' }],
}

const diseaseOptions = computed(() => {
  const base = DISEASE_PRESETS[form.category] || []
  if (form.disease_name && !base.includes(form.disease_name)) return [form.disease_name, ...base]
  return base
})

function categoryTag(cat) {
  return { INTESTINAL: 'danger', HEPATITIS: 'warning', TUBERCULOSIS: 'danger', SKIN: 'warning', OTHER: 'info' }[cat] || 'info'
}
function statusTag(st) {
  return { ACTIVE: 'danger', RELEASED: 'success', REVOKED: 'info' }[st] || 'info'
}

async function loadSummary() {
  try {
    summary.value = await blacklistApi.summary()
  } catch (e) {
    /* 拦截器已提示；统计失败不阻塞列表 */
  }
}

async function loadList() {
  loading.value = true
  try {
    const data = await blacklistApi.list({
      page: query.page,
      page_size: query.page_size,
      keyword: query.keyword || undefined,
      category: query.category || undefined,
      status: query.status || undefined,
      source_type: query.source_type || undefined,
    })
    list.value = data.list || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

function onSearch() {
  query.page = 1
  loadList()
}

function onReset() {
  query.keyword = ''
  query.category = ''
  query.status = ''
  query.source_type = ''
  query.page = 1
  loadList()
}

async function searchPersons(keyword) {
  personLoading.value = true
  try {
    const data = await personApi.list({ page: 1, page_size: 20, keyword: keyword || undefined })
    personOptions.value = data.list || []
  } finally {
    personLoading.value = false
  }
}

function onPersonChange(pid) {
  if (!pid) return
  const p = personOptions.value.find((x) => x.id === pid)
  if (p) {
    form.name = p.name || ''
    form.gender = p.gender || ''
    form.id_card_no = p.id_card_no || ''
  }
}

function openCreate() {
  Object.assign(form, emptyForm())
  dialog.isEdit = false
  dialog.id = null
  personOptions.value = []
  dialog.visible = true
  searchPersons('')
}

async function openEdit(row) {
  Object.assign(form, emptyForm())
  dialog.isEdit = true
  dialog.id = row.blacklist_id
  personOptions.value = []
  dialog.visible = true
  try {
    const data = await blacklistApi.get(row.blacklist_id)
    Object.assign(form, {
      person_id: data.person_id,
      name: data.name || '',
      gender: data.gender || '',
      id_card_no: data.id_card_no || '',
      category: data.category || '',
      disease_name: data.disease_name || '',
      source_type: data.source_type || 'MANUAL',
      reg_id: data.reg_id,
      report_id: data.report_id,
      found_date: data.found_date || '',
      remark: data.remark || '',
    })
    if (data.person_id) {
      personOptions.value = [{ id: data.person_id, name: data.name, id_card_no: data.id_card_no }]
    }
  } catch (e) {
    /* 拦截器已提示 */
  }
}

function onDialogClosed() {
  formRef.value?.resetFields()
  Object.assign(form, emptyForm())
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      const payload = { ...form }
      if (dialog.isEdit) {
        await blacklistApi.update(dialog.id, payload)
        ElMessage.success('更新成功')
      } else {
        await blacklistApi.create(payload)
        ElMessage.success('禁忌登记成功')
      }
      dialog.visible = false
      loadList()
      loadSummary()
    } catch (e) {
      /* 错误提示由响应拦截器统一弹出 */
    } finally {
      saving.value = false
    }
  })
}

function onRelease(row) {
  ElMessageBox.prompt('请输入解除原因（如复查合格、调离岗位）', `解除「${row.name}」的禁忌登记`, {
    confirmButtonText: '确认解除',
    cancelButtonText: '取消',
    inputType: 'textarea',
    inputPlaceholder: '解除原因（可选）',
  })
    .then(async ({ value }) => {
      await blacklistApi.release(row.blacklist_id, { release_reason: value || null })
      ElMessage.success('已解除禁忌登记')
      loadList()
      loadSummary()
    })
    .catch(() => {})
}

function onRemove(row) {
  ElMessageBox.confirm(`确认删除「${row.name}」的禁忌登记？删除后列表不再显示（软删保留数据）。`, '删除确认', {
    type: 'warning',
    confirmButtonText: '确认删除',
    cancelButtonText: '取消',
  })
    .then(async () => {
      await blacklistApi.remove(row.blacklist_id)
      ElMessage.success('已删除')
      loadList()
      loadSummary()
    })
    .catch(() => {})
}

onMounted(() => {
  loadSummary()
  loadList()
})
</script>

<style scoped>
.stat-row {
  margin-bottom: 16px;
}
.stat-card {
  background: #fff;
  border: 1px solid var(--c-line, #e7e0d1);
  border-radius: 14px;
  padding: 18px 20px;
  border-left: 4px solid var(--c-gold, #b8995a);
  box-shadow: 0 6px 18px rgba(20, 53, 43, 0.05);
}
.stat-card.stat-active {
  border-left-color: #c0392b;
  background: linear-gradient(135deg, #fff 0%, #fdf3f1 100%);
}
.stat-num {
  font-size: 28px;
  font-weight: 700;
  color: var(--c-primary-deep, #1e4d3f);
  line-height: 1.2;
  font-family: var(--font-serif, serif);
}
.stat-active .stat-num {
  color: #c0392b;
}
.stat-label {
  margin-top: 6px;
  font-size: 13px;
  color: var(--c-muted, #6f7a73);
}
.table-card {
  border-radius: 14px;
  border: 1px solid var(--c-line, #e7e0d1);
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.toolbar-right {
  margin-left: auto;
}
.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
.form-tip {
  font-size: 12px;
  color: var(--c-muted, #8a7d69);
  line-height: 1.6;
  margin-top: 4px;
}
:deep(.date-cell .cell) {
  white-space: nowrap;
}
</style>
