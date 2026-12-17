<template>
  <div class="guide-page">
    <!-- 屏幕工具条（打印隐藏） -->
    <div class="print-toolbar no-print">
      <el-button :icon="Back" @click="goBack">返回</el-button>
      <div class="tb-title">体检指引单 · A4 打印预览</div>
      <el-button type="primary" :icon="Printer" @click="doPrint">打印 / 另存 PDF</el-button>
    </div>

    <div v-loading="loading" class="a4-wrap">
      <div v-if="detail" class="a4-sheet">
        <!-- 抬头 -->
        <div class="g-head">
          <div class="g-brand">
            <div class="brand-mark">体</div>
            <div class="brand-text">
              <div class="brand-cn">体检康健康体检中心</div>
              <div class="brand-en">TIJIAN KANG HEALTH CHECKUP CENTER</div>
            </div>
          </div>
          <div class="g-meta">
            <div>指引单号：{{ detail.reg_no }}</div>
            <div>打印日期：{{ today }}</div>
          </div>
        </div>

        <div class="g-title">体 检 指 引 单</div>

        <!-- 条码 -->
        <div class="barcode-row">
          <img v-if="barcodeUrl" :src="barcodeUrl" class="barcode-img" alt="体检号条码" />
          <div v-else class="barcode-fallback">{{ detail.reg_no }}</div>
        </div>

        <!-- 人员信息 -->
        <table class="info-table">
          <tbody>
            <tr>
              <td class="lab">姓名</td><td class="val strong">{{ person.name || '—' }}</td>
              <td class="lab">性别</td><td class="val">{{ person.gender || '—' }}</td>
              <td class="lab">年龄</td><td class="val">{{ ageText }}</td>
            </tr>
            <tr>
              <td class="lab">身份证号</td><td class="val" colspan="3">{{ person.id_card_no || '—' }}</td>
              <td class="lab">联系电话</td><td class="val">{{ person.phone || '—' }}</td>
            </tr>
            <tr>
              <td class="lab">单位</td><td class="val" colspan="3">{{ detail.unit_name || '—' }}</td>
              <td class="lab">体检类型</td><td class="val">{{ detail.exam_type_text || examTypeText(detail.exam_type) }}</td>
            </tr>
            <tr>
              <td class="lab">体检套餐</td><td class="val" colspan="3">{{ packageName }}</td>
              <td class="lab">批次号</td><td class="val">{{ detail.batch_no || '—' }}</td>
            </tr>
            <tr>
              <td class="lab">登记日期</td><td class="val">{{ fmtDate(detail.register_at) }}</td>
              <td class="lab">证类</td><td class="val">{{ certText(detail.cert_type) }}</td>
              <td class="lab">登记状态</td><td class="val">{{ detail.status_text || detail.status }}</td>
            </tr>
          </tbody>
        </table>

        <!-- 科室检查指引 -->
        <div class="sec-title">科室检查指引（请按科室依次完成）</div>
        <template v-if="groups.length">
          <div v-for="g in groups" :key="g.dept_id" class="dept-block">
            <div class="dept-name">
              <span class="dept-dot"></span>{{ g.dept_name }}
              <span class="dept-count">{{ g.items.length }} 项</span>
            </div>
            <table class="guide-table">
              <thead>
                <tr><th style="width:46px">序号</th><th>检查项目</th><th style="width:96px">状态</th></tr>
              </thead>
              <tbody>
                <tr v-for="(it, i) in g.items" :key="it.id">
                  <td class="c">{{ i + 1 }}</td>
                  <td>{{ it.item_name }}</td>
                  <td class="c">
                    <span class="status-tag" :class="statusClass(it.status)">{{ orderStatusText(it.status) }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
        <div v-else class="no-order">
          该登记单尚未分检生成科室指引单。请先在「分诊叫号」完成分检；本单可作为空白体检指引单打印。
        </div>

        <!-- 注意事项 -->
        <div class="notice">
          <div class="notice-title">体检须知</div>
          <ol>
            <li>请持本指引单及本人身份证到各科室依次检查，完成后由科室医生录入结果并签章确认。</li>
            <li>空腹项目（如静脉采血、腹部 B 超、C14 呼气试验等）请优先完成，采血后再进食。</li>
            <li>检查过程中如有不适请立即告知医护人员；女性受检者请提前告知是否妊娠。</li>
            <li>全部项目完成后，请将本指引单交回总检台，由主检医师审核并出具体检报告。</li>
          </ol>
        </div>

        <!-- 签名区 -->
        <div class="sign-row">
          <div class="sign-item">体检人签字：<span class="sign-line"></span></div>
          <div class="sign-item">总检台接收：<span class="sign-line"></span></div>
          <div class="sign-item org">体检康健康体检中心（盖章）</div>
        </div>
      </div>

      <el-empty v-else-if="!loading" description="未找到该体检登记单" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Back, Printer } from '@element-plus/icons-vue'
import { printApi, regApi } from '../../api/biz'
import { packagesApi } from '../../api/baseData'

const route = useRoute()
const router = useRouter()
const regId = route.query.reg_id

const loading = ref(false)
const detail = ref(null)
const barcodeUrl = ref('')
const packageMap = ref({})
const today = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })

const EXAM_TYPE_TEXT = {
  GENERAL: '普通体检', PRACTITIONER: '从业人员健康检查', OCCUPATIONAL: '职业健康检查', INDUSTRY: '工矿体检',
}
const ORDER_STATUS_TEXT = {
  PENDING: '待检查', DOING: '检查中', DONE: '已完成', SKIP: '已弃检', CANCEL: '已取消',
}

const person = computed(() => detail.value?.person || {})
const packageName = computed(() => {
  const id = detail.value?.package_id
  return (id && packageMap.value[id]) || '—'
})
const ageText = computed(() => {
  const b = person.value.birth_date
  if (!b) return '—'
  const d = new Date(String(b).slice(0, 10))
  if (isNaN(d)) return '—'
  const now = new Date()
  let age = now.getFullYear() - d.getFullYear()
  const m = now.getMonth() - d.getMonth()
  if (m < 0 || (m === 0 && now.getDate() < d.getDate())) age -= 1
  return age >= 0 ? `${age} 岁` : '—'
})

const groups = computed(() => {
  const map = new Map()
  for (const o of detail.value?.orders || []) {
    const key = o.dept_id ?? 0
    if (!map.has(key)) map.set(key, { dept_id: key, dept_name: o.dept_name || '其他科室', items: [] })
    map.get(key).items.push(o)
  }
  return Array.from(map.values())
})

function examTypeText(s) { return EXAM_TYPE_TEXT[s] || s || '—' }
function certText(s) {
  if (s === 'CERT_HEALTH') return '健康证'
  if (s === 'CERT_TRAIN') return '培训证'
  return s || '—'
}
function orderStatusText(s) { return ORDER_STATUS_TEXT[s] || s || '待检查' }
function statusClass(s) {
  if (s === 'DONE') return 'is-done'
  if (s === 'SKIP' || s === 'CANCEL') return 'is-skip'
  if (s === 'DOING') return 'is-doing'
  return 'is-pending'
}
function fmtDate(v) { return v ? String(v).replace('T', ' ').slice(0, 10) : '—' }

async function load() {
  if (!regId) { ElMessage.warning('缺少 reg_id 参数'); return }
  loading.value = true
  try {
    const d = await regApi.get(Number(regId))
    detail.value = d
    const pk = await packagesApi.list({ page_size: 500 }).catch(() => ({ list: [] }))
    packageMap.value = Object.fromEntries((pk.list || []).map((p) => [p.id, p.package_name]))
    try {
      const blob = await printApi.barcode(d.reg_no)
      barcodeUrl.value = URL.createObjectURL(blob)
    } catch { /* 条码失败不阻塞指引单 */ }
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function goBack() { router.back() }
function doPrint() { setTimeout(() => window.print(), 120) }

onMounted(load)
</script>

<style scoped>
.guide-page { min-height: 100vh; background: #e9e6df; padding-bottom: 40px; }
.print-toolbar {
  position: sticky; top: 0; z-index: 10; display: flex; align-items: center; justify-content: space-between;
  padding: 12px 28px; background: rgba(255,255,255,0.96); border-bottom: 1px solid #e3ddcf; box-shadow: 0 2px 10px rgba(0,0,0,0.05);
}
.tb-title { font-weight: 700; color: var(--c-primary-deep, #1e4d3f); letter-spacing: 1px; }
.a4-wrap { display: flex; justify-content: center; padding: 26px 16px 0; }
.a4-sheet {
  width: 210mm; min-height: 297mm; background: #fff; padding: 16mm 15mm;
  box-shadow: 0 8px 34px rgba(31,42,36,0.16); color: #1f2a24; font-size: 12.5px; line-height: 1.6;
}

.g-head { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2.5px solid #0f5132; padding-bottom: 12px; }
.g-brand { display: flex; align-items: center; gap: 12px; }
.brand-mark {
  width: 42px; height: 42px; border-radius: 10px; background: linear-gradient(135deg, #1e4d3f, #2f6b57);
  color: #e8d9b0; font-size: 22px; font-weight: 700; display: flex; align-items: center; justify-content: center;
  font-family: "STSong", "SimSun", serif;
}
.brand-cn { font-size: 20px; font-weight: 700; color: #0f5132; letter-spacing: 3px; }
.brand-en { font-size: 9px; color: #8a7a4f; letter-spacing: 1.5px; margin-top: 2px; }
.g-meta { text-align: right; font-size: 11px; color: #556; line-height: 1.9; }
.g-title { text-align: center; font-size: 23px; font-weight: 700; letter-spacing: 12px; color: #0f5132; margin: 14px 0 10px; font-family: "STSong", "SimSun", serif; }

.barcode-row { display: flex; flex-direction: column; align-items: center; margin: 4px 0 14px; }
.barcode-img { width: 64mm; height: auto; }
.barcode-fallback { font-family: "Consolas", monospace; font-size: 18px; letter-spacing: 2px; padding: 8px 16px; border: 1px dashed #9bb3a6; border-radius: 6px; }
.barcode-no { font-family: "Consolas", monospace; font-size: 13px; font-weight: 700; letter-spacing: 2px; color: #0f5132; margin-top: 2px; }

.info-table { width: 100%; border-collapse: collapse; margin-bottom: 14px; }
.info-table td { border: 1px solid #c9d4cd; padding: 7px 10px; }
.info-table .lab { background: #eef4f0; color: #33503f; font-weight: 600; width: 92px; white-space: nowrap; }
.info-table .val { width: 25%; }
.info-table .strong { font-weight: 700; font-size: 13.5px; }

.sec-title { font-size: 14px; font-weight: 700; color: #0f5132; margin: 16px 0 9px; padding-left: 10px; border-left: 3px solid #b8995a; }
.dept-block { margin-bottom: 12px; }
.dept-name {
  font-size: 12.5px; font-weight: 700; color: #33503f; background: #f4f8f5;
  padding: 6px 10px; border-left: 3px solid #0f5132; display: flex; align-items: center; gap: 8px;
}
.dept-dot { width: 7px; height: 7px; border-radius: 50%; background: #b8995a; }
.dept-count { margin-left: auto; font-size: 11px; color: #7a857e; font-weight: 500; }
.guide-table { width: 100%; border-collapse: collapse; }
.guide-table th { background: #0f5132; color: #fff; padding: 7px 8px; font-weight: 600; font-size: 12px; }
.guide-table td { border: 1px solid #d7e0db; padding: 6px 8px; }
.guide-table .c { text-align: center; white-space: nowrap; }
.status-tag { display: inline-block; font-size: 11px; padding: 1px 8px; border-radius: 3px; }
.status-tag.is-done { background: #e3f4ea; color: #1e7a4d; }
.status-tag.is-doing { background: #fdf3dd; color: #9a6b12; }
.status-tag.is-pending { background: #eef2f0; color: #5a6b62; }
.status-tag.is-skip { background: #f1f1f1; color: #999; text-decoration: line-through; }
.no-order { border: 1px dashed #c9d4cd; border-radius: 6px; padding: 18px; text-align: center; color: #9aa39c; font-size: 12px; }

.notice { margin-top: 16px; border: 1px solid #d7e0db; border-radius: 8px; padding: 10px 16px; background: #fcfdfc; }
.notice-title { font-weight: 700; color: #33503f; margin-bottom: 4px; }
.notice ol { margin: 0; padding-left: 20px; color: #44504a; line-height: 1.9; font-size: 11.5px; }

.sign-row { display: flex; justify-content: space-between; align-items: flex-end; margin-top: 34px; gap: 18px; }
.sign-item { font-size: 12.5px; color: #33403a; }
.sign-line { display: inline-block; min-width: 110px; border-bottom: 1px solid #33403a; text-align: center; padding: 0 10px; }
.sign-item.org { color: #0f5132; font-weight: 600; }

@media print {
  .guide-page { background: #fff; padding-bottom: 0; }
  .no-print { display: none !important; }
  body * { visibility: hidden; }
  .a4-sheet, .a4-sheet * { visibility: visible; }
  .a4-sheet { position: absolute; left: 0; top: 0; width: 100%; min-height: auto; box-shadow: none; padding: 10mm 12mm; }
  .a4-wrap { padding: 0; }
}
</style>
