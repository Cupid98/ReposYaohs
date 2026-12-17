<template>
  <div class="preview-page">
    <!-- 屏幕工具条（打印时隐藏） -->
    <div class="print-toolbar no-print">
      <el-button :icon="Back" @click="goBack">返回</el-button>
      <div class="tb-title">体检报告预览 · A4 正式版式</div>
      <el-button type="primary" :icon="Printer" :loading="printing" @click="doPrint">打印 / 另存 PDF</el-button>
    </div>

    <div v-loading="loading" class="a4-wrap">
      <div v-if="report" class="a4-sheet">
        <!-- 报告抬头 -->
        <div class="rpt-head">
          <div class="rpt-brand">
            <div class="brand-mark">体</div>
            <div class="brand-text">
              <div class="brand-cn">体检康健康体检中心</div>
              <div class="brand-en">TIJIAN KANG HEALTH CHECKUP CENTER</div>
            </div>
          </div>
          <div class="rpt-meta">
            <div>报告编号：{{ report.report_no }}</div>
            <div>登记号：{{ report.reg_no }}</div>
            <div>打印日期：{{ today }}</div>
          </div>
        </div>
        <div class="rpt-title">健 康 体 检 报 告</div>

        <!-- 人员信息 -->
        <table class="info-table">
          <tbody>
            <tr>
              <td class="lab">姓名</td><td class="val">{{ report.person_name }}</td>
              <td class="lab">性别</td><td class="val">{{ report.gender || '—' }}</td>
              <td class="lab">年龄</td><td class="val">{{ ageText }}</td>
            </tr>
            <tr>
              <td class="lab">身份证号</td><td class="val" colspan="3">{{ report.id_card_no || '—' }}</td>
              <td class="lab">体检类型</td><td class="val">{{ examTypeText(report.exam_type) }}</td>
            </tr>
            <tr>
              <td class="lab">单位</td><td class="val" colspan="3">{{ report.unit_name || '—' }}</td>
              <td class="lab">登记日期</td><td class="val">{{ fmtDate(report.register_at) }}</td>
            </tr>
            <tr>
              <td class="lab">主检医师</td><td class="val" colspan="3">{{ report.chief_doctor_name || '—' }}</td>
              <td class="lab">审核日期</td><td class="val">{{ fmtDate(report.audit_at) }}</td>
            </tr>
          </tbody>
        </table>

        <!-- 总体结论 + 印章 -->
        <div class="concl-banner" :class="conclClass">
          <span class="concl-label">总体结论</span>
          <span class="concl-value">{{ overallText(report.overall_result) }}</span>
          <div v-if="report.overall_result === 'PASS'" class="seal">合格</div>
          <div v-else-if="report.overall_result === 'FAIL'" class="seal seal-red">不合格</div>
        </div>

        <!-- 科室检查结果 -->
        <div class="sec-title">一、各科室检查结果</div>
        <template v-if="groupedResults.length">
          <div v-for="g in groupedResults" :key="g.dept_id" class="dept-group">
            <div class="dept-name">{{ g.dept_name }}</div>
            <table class="result-table">
              <thead>
                <tr>
                  <th style="width:40px">序号</th><th>检查项目</th><th style="width:118px">结果</th>
                  <th style="width:64px">单位</th><th style="width:128px">参考范围</th>
                  <th style="width:60px">异常</th><th style="width:88px">检查医师</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(it, i) in g.items" :key="it.id" :class="{ 'row-abnormal': it.is_abnormal }">
                  <td class="c">{{ i + 1 }}</td>
                  <td>{{ it.item_name }}</td>
                  <td class="c strong">{{ resultText(it) }}</td>
                  <td class="c">{{ it.unit || '' }}</td>
                  <td class="c muted">{{ it.reference_range || '—' }}</td>
                  <td class="c">
                    <span v-if="it.is_abnormal" class="abn-tag">异常</span>
                    <span v-else class="ok-tag">正常</span>
                  </td>
                  <td class="c">{{ it.doctor_name || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
        <div v-else class="no-result">暂无科室检查结果</div>

        <!-- 主检意见 -->
        <div class="sec-title">二、主检医师意见</div>
        <div class="opinion-box">{{ report.chief_opinion || '本次体检各项指标未见明显异常，综合评定为合格。' }}</div>

        <!-- 签名区 -->
        <div class="sign-row">
          <div class="sign-item">主检医师签字：<span class="sign-line">{{ report.chief_doctor_name || '' }}</span></div>
          <div class="sign-item">审核日期：{{ fmtDate(report.audit_at) }}</div>
          <div class="sign-item org">体检康健康体检中心（盖章）</div>
        </div>

        <div class="rpt-note">
          说明：本报告仅对本次体检所检项目及标本负责；如对结果有疑问，请于报告出具后 7 日内申请复查。体检结论以主检医师审核签发为准。
        </div>
      </div>

      <el-empty v-else-if="!loading" description="未找到该报告" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Back, Printer } from '@element-plus/icons-vue'
import { reportApi } from '../../api/biz'

const route = useRoute()
const router = useRouter()
const reportId = route.query.report_id

const loading = ref(false)
const printing = ref(false)
const report = ref(null)
const today = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })

const EXAM_TYPE_TEXT = {
  GENERAL: '普通体检', PRACTITIONER: '从业人员健康检查', OCCUPATIONAL: '职业健康检查', INDUSTRY: '工矿体检',
}
const OVERALL_TEXT = { PASS: '合格', FAIL: '不合格', RECHECK: '复查', TRANSFER: '调离' }

const groupedResults = computed(() => {
  const map = new Map()
  for (const it of report.value?.exam_results || []) {
    const key = it.dept_id ?? 0
    if (!map.has(key)) map.set(key, { dept_id: key, dept_name: it.dept_name || '其他科室', items: [] })
    map.get(key).items.push(it)
  }
  return Array.from(map.values())
})

const ageText = computed(() => {
  const b = report.value?.birth_date
  if (!b) return '—'
  const d = new Date(String(b).slice(0, 10))
  if (isNaN(d)) return '—'
  const now = new Date()
  let age = now.getFullYear() - d.getFullYear()
  const m = now.getMonth() - d.getMonth()
  if (m < 0 || (m === 0 && now.getDate() < d.getDate())) age -= 1
  return age >= 0 ? `${age} 岁` : '—'
})

const conclClass = computed(() => {
  const s = report.value?.overall_result
  if (s === 'PASS') return 'is-pass'
  if (s === 'FAIL') return 'is-fail'
  return 'is-warn'
})

function examTypeText(s) { return EXAM_TYPE_TEXT[s] || s || '—' }
function overallText(s) { return OVERALL_TEXT[s] || s || '—' }
function fmtDate(v) { return v ? String(v).replace('T', ' ').slice(0, 10) : '—' }
function resultText(it) {
  if (it.result_value != null && it.result_value !== '') return it.result_value
  if (it.result_num != null) return String(it.result_num)
  return '—'
}

async function load() {
  if (!reportId) { ElMessage.warning('缺少 report_id 参数'); return }
  loading.value = true
  try {
    report.value = await reportApi.get(reportId)
  } catch { /* 拦截器已提示 */ } finally {
    loading.value = false
  }
}

function goBack() { router.back() }

async function doPrint() {
  printing.value = true
  try {
    await reportApi.print(reportId)
  } catch { /* 打印标记失败不阻塞 */ }
  setTimeout(() => {
    window.print()
    printing.value = false
  }, 200)
}

onMounted(load)
</script>

<style scoped>
.preview-page { min-height: 100vh; background: #e9e6df; padding-bottom: 40px; }
.print-toolbar {
  position: sticky; top: 0; z-index: 10; display: flex; align-items: center; justify-content: space-between;
  padding: 12px 28px; background: rgba(255,255,255,0.96); border-bottom: 1px solid #e3ddcf; box-shadow: 0 2px 10px rgba(0,0,0,0.05);
}
.tb-title { font-weight: 700; color: var(--c-primary-deep, #1e4d3f); letter-spacing: 1px; }
.a4-wrap { display: flex; justify-content: center; padding: 26px 16px 0; }
.a4-sheet {
  width: 210mm; min-height: 297mm; background: #fff; padding: 18mm 16mm;
  box-shadow: 0 8px 34px rgba(31,42,36,0.16); color: #1f2a24; font-size: 12.5px; line-height: 1.6;
}
.rpt-head { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2.5px solid #0f5132; padding-bottom: 12px; }
.rpt-brand { display: flex; align-items: center; gap: 12px; }
.brand-mark {
  width: 42px; height: 42px; border-radius: 10px; background: linear-gradient(135deg, #1e4d3f, #2f6b57);
  color: #e8d9b0; font-size: 22px; font-weight: 700; display: flex; align-items: center; justify-content: center;
  font-family: "STSong", "SimSun", serif;
}
.brand-cn { font-size: 20px; font-weight: 700; color: #0f5132; letter-spacing: 3px; }
.brand-en { font-size: 9px; color: #8a7a4f; letter-spacing: 1.5px; margin-top: 2px; }
.rpt-meta { text-align: right; font-size: 11px; color: #556; line-height: 1.9; }
.rpt-title { text-align: center; font-size: 23px; font-weight: 700; letter-spacing: 12px; color: #0f5132; margin: 16px 0 18px; font-family: "STSong", "SimSun", serif; }

.info-table { width: 100%; border-collapse: collapse; margin-bottom: 14px; }
.info-table td { border: 1px solid #c9d4cd; padding: 7px 10px; }
.info-table .lab { background: #eef4f0; color: #33503f; font-weight: 600; width: 92px; white-space: nowrap; }
.info-table .val { width: 25%; }

.concl-banner { position: relative; display: flex; align-items: center; gap: 16px; padding: 12px 18px; border: 1.5px solid #0f5132; border-radius: 8px; margin: 6px 0 18px; background: #f4f9f6; }
.concl-banner.is-pass { border-color: #2f6b57; background: #f1f8f4; }
.concl-banner.is-fail { border-color: #c0392b; background: #fdf3f2; }
.concl-banner.is-warn { border-color: #b8995a; background: #fbf7ee; }
.concl-label { font-size: 13px; color: #5a6b62; }
.concl-value { font-size: 21px; font-weight: 700; color: #0f5132; letter-spacing: 4px; }
.is-fail .concl-value { color: #c0392b; }
.is-warn .concl-value { color: #8a6d3b; }
.seal {
  position: absolute; right: 22px; top: 50%; transform: translateY(-50%) rotate(-12deg);
  width: 56px; height: 56px; border: 2.5px solid #c0392b; border-radius: 50%; color: #c0392b;
  font-size: 17px; font-weight: 700; display: flex; align-items: center; justify-content: center; letter-spacing: 2px;
  background: rgba(255,255,255,0.5);
}
.seal-red { font-size: 13px; }

.sec-title { font-size: 14px; font-weight: 700; color: #0f5132; margin: 18px 0 9px; padding-left: 10px; border-left: 3px solid #b8995a; }
.dept-group { margin-bottom: 12px; }
.dept-name { font-size: 12.5px; font-weight: 700; color: #33503f; background: #f4f8f5; padding: 5px 10px; border-left: 3px solid #0f5132; }
.result-table { width: 100%; border-collapse: collapse; }
.result-table th { background: #0f5132; color: #fff; padding: 7px 8px; font-weight: 600; font-size: 12px; }
.result-table td { border: 1px solid #d7e0db; padding: 6px 8px; }
.result-table .c { text-align: center; white-space: nowrap; }
.result-table .strong { font-weight: 700; color: #1f2a24; }
.result-table .muted { color: #7a857e; }
.row-abnormal td { background: #fdf0ef; }
.abn-tag { display: inline-block; background: #c0392b; color: #fff; font-size: 11px; padding: 1px 7px; border-radius: 3px; }
.ok-tag { color: #8aa094; font-size: 11px; }
.no-result { border: 1px dashed #c9d4cd; border-radius: 6px; padding: 22px; text-align: center; color: #9aa39c; }

.opinion-box { border: 1px solid #c9d4cd; border-radius: 6px; padding: 12px 15px; line-height: 2; white-space: pre-wrap; min-height: 72px; background: #fcfdfc; }
.sign-row { display: flex; justify-content: space-between; align-items: flex-end; margin-top: 38px; gap: 18px; }
.sign-item { font-size: 12.5px; color: #33403a; }
.sign-line { display: inline-block; min-width: 120px; border-bottom: 1px solid #33403a; text-align: center; padding: 0 10px; font-weight: 600; color: #0f5132; }
.sign-item.org { color: #0f5132; font-weight: 600; }
.rpt-note { margin-top: 24px; padding-top: 10px; border-top: 1px dashed #c2cbc5; font-size: 10.5px; color: #8a938d; line-height: 1.9; }

@media print {
  .preview-page { background: #fff; padding-bottom: 0; }
  .no-print { display: none !important; }
  body * { visibility: hidden; }
  .a4-sheet, .a4-sheet * { visibility: visible; }
  .a4-sheet { position: absolute; left: 0; top: 0; width: 100%; min-height: auto; box-shadow: none; padding: 10mm 12mm; }
  .a4-wrap { padding: 0; }
}
</style>
