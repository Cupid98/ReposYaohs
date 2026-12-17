<template>
  <div class="staff-page">
    <div class="k-card table-card">
      <div class="k-card-header">
        <span class="k-card-title">人员管理</span>
        <div class="header-actions">
          <el-input
            v-model="query.keyword"
            placeholder="账号 / 姓名 / 电话"
            clearable
            class="search-input"
            :prefix-icon="Search"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <el-select v-model="query.dept_id" placeholder="科室" clearable class="filter-select" @change="onSearch">
            <el-option v-for="d in deptOptions" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
          <el-select v-model="query.status" placeholder="状态" clearable class="filter-select" @change="onSearch">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
          <el-button type="primary" :icon="Search" @click="onSearch">查询</el-button>
          <el-button type="primary" :icon="Plus" @click="openCreate">新增人员</el-button>
        </div>
      </div>

      <el-table :data="list" v-loading="loading" stripe class="staff-table">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="username" label="登录账号" width="120" />
        <el-table-column prop="real_name" label="姓名" width="100" />
        <el-table-column prop="gender" label="性别" width="70" align="center" />
        <el-table-column prop="phone" label="电话" width="130" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="title" label="职称" width="110" />
        <el-table-column label="角色" min-width="150">
          <template #default="{ row }">
            <el-tag
              v-for="r in (row.role_names || '').split(',').filter(Boolean)"
              :key="r"
              size="small"
              effect="light"
              class="role-tag"
            >{{ r }}</el-tag>
            <span v-if="!row.role_names" class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-switch :model-value="row.status === 1" @change="toggleStatus(row)" />
          </template>
        </el-table-column>
        <el-table-column label="最近登录" width="160">
          <template #default="{ row }">{{ fmt(row.last_login_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="232" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="warning" @click="resetPassword(row)">重置密码</el-button>
            <el-button link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无人员" :image-size="90" /></template>
      </el-table>

      <div class="pager">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next"
          :total="total"
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          @current-change="onPage"
          @size-change="onSize"
        />
      </div>
    </div>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑人员' : '新增人员'" width="640px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="登录账号" prop="username">
              <el-input v-model="form.username" :disabled="!!editingId" placeholder="如 zhangsan" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="姓名" prop="real_name">
              <el-input v-model="form.real_name" placeholder="真实姓名" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="密码" prop="password">
              <el-input
                v-model="form.password"
                type="password"
                show-password
                :placeholder="editingId ? '留空则不修改' : '至少 6 位'"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="性别">
              <el-select v-model="form.gender" class="full" clearable>
                <el-option label="男" value="男" />
                <el-option label="女" value="女" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="电话">
              <el-input v-model="form.phone" placeholder="手机号码" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="所属科室">
              <el-select v-model="form.dept_id" class="full" clearable>
                <el-option v-for="d in deptOptions" :key="d.id" :label="d.dept_name" :value="d.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="职称">
              <el-input v-model="form.title" placeholder="如 主治医师" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="启用" inactive-text="停用" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="角色">
              <el-select v-model="form.role_ids" multiple collapse-tags class="full" placeholder="选择一个或多个角色">
                <el-option v-for="r in roleOptions" :key="r.id" :label="r.role_name" :value="r.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import {
  getUsers, createUser, updateUser, deleteUser, setUserStatus, getDepts, getRoles,
} from '../../api/system'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = reactive({ keyword: '', dept_id: null, status: null })

const deptOptions = ref([])
const roleOptions = ref([])

const dialogVisible = ref(false)
const saving = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({
  username: '', password: '', real_name: '', gender: '', phone: '',
  dept_id: null, title: '', status: 1, role_ids: [],
})

const rules = {
  username: [{ required: true, message: '请输入登录账号', trigger: 'blur' }],
  real_name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  password: [{
    validator: (rule, value, cb) => {
      if (!editingId.value && !value) return cb(new Error('新增人员必须设置密码'))
      if (value && value.length < 6) return cb(new Error('密码至少 6 位'))
      cb()
    },
    trigger: 'blur',
  }],
}

function fmt(v) {
  return v ? String(v).replace('T', ' ').slice(0, 16) : '—'
}

function mapRoleIds(row) {
  return (row.role_codes || '')
    .split(',')
    .filter(Boolean)
    .map((code) => roleOptions.value.find((r) => r.role_code === code)?.id)
    .filter(Boolean)
}

async function load() {
  loading.value = true
  try {
    const data = await getUsers({
      page: page.value,
      page_size: pageSize.value,
      keyword: query.keyword || undefined,
      dept_id: query.dept_id ?? undefined,
      status: query.status ?? undefined,
    })
    list.value = data.list || []
    total.value = data.total || 0
  } catch (e) {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function onSearch() { page.value = 1; load() }
function onPage(p) { page.value = p; load() }
function onSize(s) { pageSize.value = s; page.value = 1; load() }

function resetForm() {
  Object.assign(form, {
    username: '', password: '', real_name: '', gender: '', phone: '',
    dept_id: null, title: '', status: 1, role_ids: [],
  })
}

function openCreate() {
  editingId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, {
    username: row.username,
    password: '',
    real_name: row.real_name,
    gender: row.gender || '',
    phone: row.phone || '',
    dept_id: row.dept_id ?? null,
    title: row.title || '',
    status: row.status ?? 1,
    role_ids: mapRoleIds(row),
  })
  dialogVisible.value = true
}

async function onSave() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = { ...form }
    if (editingId.value) {
      await updateUser(editingId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await createUser(payload)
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

async function toggleStatus(row) {
  const next = row.status === 1 ? 0 : 1
  try {
    await setUserStatus(row.id, next)
    row.status = next
    ElMessage.success(next ? '已启用' : '已停用')
  } catch (e) { /* ignore */ }
}

async function resetPassword(row) {
  try {
    const { value } = await ElMessageBox.prompt(`为「${row.real_name}」设置新密码（至少 6 位）`, '重置密码', {
      inputPattern: /.{6,}/,
      inputErrorMessage: '密码至少 6 位',
      confirmButtonText: '确定',
      cancelButtonText: '取消',
    })
    await updateUser(row.id, {
      username: row.username,
      real_name: row.real_name,
      gender: row.gender,
      phone: row.phone,
      dept_id: row.dept_id,
      title: row.title,
      status: row.status,
      role_ids: mapRoleIds(row),
      password: value,
    })
    ElMessage.success('密码已重置')
  } catch (e) {
    /* 用户取消或请求失败（失败已由拦截器提示） */
  }
}

async function onDelete(row) {
  await ElMessageBox.confirm(`确认删除人员「${row.real_name}（${row.username}）」？`, '删除确认', { type: 'warning' })
  await deleteUser(row.id)
  ElMessage.success('删除成功')
  load()
}

onMounted(async () => {
  try {
    const [d, r] = await Promise.all([getDepts(), getRoles()])
    deptOptions.value = d || []
    roleOptions.value = r || []
  } catch (e) { /* ignore */ }
  load()
})
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.header-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.search-input { width: 210px; }
.filter-select { width: 140px; }
.staff-table { margin-top: 14px; }
.role-tag { margin-right: 4px; margin-bottom: 2px; }
.muted { color: var(--c-muted); font-size: 12px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
.full { width: 100%; }
</style>
