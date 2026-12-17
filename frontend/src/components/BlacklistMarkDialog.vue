<template>
  <el-dialog
    :model-value="modelValue"
    :title="title"
    width="600px"
    append-to-body
    @update:model-value="(v) => $emit('update:modelValue', v)"
    @closed="onClosed"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
      <el-form-item label="来源">
        <el-tag size="small" type="warning" effect="light">{{ sourceName }}</el-tag>
        <span class="src-hint">由业务节点带入，提交后可在「体检业务 → 禁忌黑名单」台账查看与解除</span>
      </el-form-item>

      <el-form-item label="人员">
        <div class="person-line">
          <span class="p-name">{{ form.name || '—' }}</span>
          <span v-if="form.gender" class="p-meta">{{ form.gender }}</span>
          <span v-if="form.id_card_no" class="p-meta">{{ maskId(form.id_card_no) }}</span>
          <span v-if="form.reg_id" class="p-meta">登记单 #{{ form.reg_id }}</span>
          <span v-if="form.report_id" class="p-meta">报告 #{{ form.report_id }}</span>
        </div>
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
          <el-form-item label="发现日期">
            <el-date-picker v-model="form.found_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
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

      <el-form-item label="备注">
        <el-input
          v-model="form.remark"
          type="textarea"
          :rows="2"
          maxlength="500"
          show-word-limit
          placeholder="可记录异常项目、检查/总检结论等来源依据"
        />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submit">确认标识</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { blacklistApi } from '../api/biz'

const CATEGORY_NAMES = {
  INTESTINAL: '消化道传染病（痢疾、伤寒副伤寒等）',
  HEPATITIS: '病毒性肝炎（甲肝、戊肝等）',
  TUBERCULOSIS: '活动性肺结核',
  SKIN: '化脓性或渗出性皮肤病',
  OTHER: '其他职业禁忌',
}
const SOURCE_NAMES = {
  REG: '登记标识',
  EXAM: '体检发现',
  REPORT: '总检报告',
  MANUAL: '手工登记',
}
const DISEASE_PRESETS = {
  INTESTINAL: ['细菌性痢疾', '伤寒', '副伤寒', '感染性腹泻', '其他消化道传染病'],
  HEPATITIS: ['甲型病毒性肝炎', '戊型病毒性肝炎', '其他病毒性肝炎'],
  TUBERCULOSIS: ['活动性肺结核'],
  SKIN: ['化脓性皮肤病', '渗出性皮肤病', '其他活动性皮肤病'],
  OTHER: ['其他职业禁忌'],
}

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  regId: { type: [Number, String], default: null },
  reportId: { type: [Number, String], default: null },
  person: { type: Object, default: () => ({}) },
  source: { type: String, default: 'MANUAL' },
  defaultCategory: { type: String, default: '' },
  defaultDisease: { type: String, default: '' },
  defaultRemark: { type: String, default: '' },
  title: { type: String, default: '禁忌标识' },
})
const emit = defineEmits(['update:modelValue', 'success'])

const formRef = ref()
const saving = ref(false)

const emptyForm = () => ({
  person_id: props.person?.person_id || null,
  name: props.person?.name || '',
  gender: props.person?.gender || '',
  id_card_no: props.person?.id_card_no || '',
  category: props.defaultCategory || '',
  disease_name: props.defaultDisease || '',
  source_type: props.source || 'MANUAL',
  reg_id: props.regId || null,
  report_id: props.reportId || null,
  found_date: new Date().toISOString().slice(0, 10),
  remark: props.defaultRemark || '',
})
const form = reactive(emptyForm())

const rules = {
  category: [{ required: true, message: '请选择禁忌类别', trigger: 'change' }],
  disease_name: [{ required: true, message: '请选择或输入具体病种', trigger: 'change' }],
}

const sourceName = computed(() => SOURCE_NAMES[props.source] || props.source)
const diseaseOptions = computed(() => {
  const base = DISEASE_PRESETS[form.category] || []
  if (form.disease_name && !base.includes(form.disease_name)) return [form.disease_name, ...base]
  return base
})

function maskId(id) {
  if (!id) return ''
  const s = String(id)
  return s.length >= 10 ? `${s.slice(0, 6)}********${s.slice(-4)}` : s
}

watch(
  () => props.modelValue,
  (v) => {
    if (v) Object.assign(form, emptyForm())
  },
)

function close() {
  emit('update:modelValue', false)
}
function onClosed() {
  formRef.value?.resetFields()
}

async function submit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      await blacklistApi.create({ ...form })
      ElMessage.success('已加入禁忌黑名单')
      emit('success', { ...form })
      close()
    } catch (e) {
      /* 错误提示由响应拦截器统一弹出（如重复登记 409） */
    } finally {
      saving.value = false
    }
  })
}
</script>

<style scoped>
.src-hint {
  margin-left: 10px;
  font-size: 12px;
  color: var(--c-muted, #8a7d69);
}
.person-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.p-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--c-primary-deep, #1e4d3f);
}
.p-meta {
  font-size: 13px;
  color: var(--c-muted, #6f7a73);
}
</style>
