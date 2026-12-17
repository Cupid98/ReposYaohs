<template>
  <div class="appt-page">
    <div class="k-card table-card">
      <div class="k-card-header">
        <span class="k-card-title">体检登记</span>
        <div class="header-actions">
          <el-input
            v-model="query.keyword"
            placeholder="登记号 / 姓名 / 身份证"
            clearable
            class="search-input"
            :prefix-icon="Search"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <el-select v-model="query.exam_type" placeholder="体检类型" clearable class="filter-select" @change="onSearch">
            <el-option v-for="(t, k) in examTypeMap" :key="k" :label="t" :value="k" />
          </el-select>
          <el-select v-model="query.status" placeholder="登记状态" clearable class="filter-select" @change="onSearch">
            <el-option v-for="(t, k) in statusMap" :key="k" :label="t" :value="k" />
          </el-select>
          <el-button type="primary" :icon="Search" @click="onSearch">查询</el-button>
          <el-button :icon="RefreshLeft" @click="onReset">重置</el-button>
          <el-button :icon="Upload" @click="openImport">批量导入</el-button>
          <el-button type="primary" :icon="Plus" @click="openCreate">新建登记</el-button>
        </div>
      </div>

      <div class="status-pills">
        <el-radio-group v-model="query.status" size="small" @change="onSearch">
          <el-radio-button label="">全部</el-radio-button>
          <el-radio-button label="REGISTERED">已登记</el-radio-button>
          <el-radio-button label="CHARGED">已收费</el-radio-button>
          <el-radio-button label="ASSIGNED">已分检</el-radio-button>
          <el-radio-button label="EXAMINING">检查中</el-radio-button>
          <el-radio-button label="PENDING_AUDIT">待总检</el-radio-button>
          <el-radio-button label="AUDITED">已审核</el-radio-button>
          <el-radio-button label="REPORTED">已出报告</el-radio-button>
        </el-radio-group>
      </div>

      <el-table :data="list" v-loading="loading" stripe class="appt-table">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="reg_no" label="登记号" width="140" />
        <el-table-column prop="person_name" label="姓名" width="90" />
        <el-table-column prop="gender" label="性别" width="64" align="center" />
        <el-table-column prop="id_card_no" label="身份证号" width="170" show-overflow-tooltip />
        <el-table-column prop="exam_type_text" label="体检类型" width="120" />
        <el-table-column prop="package_name" label="体检套餐" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">{{ row.package_name || '—' }}</template>
        </el-table-column>
        <el-table-column prop="unit_name" label="单位" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">{{ row.unit_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="104" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small" effect="light">{{ row.status_text }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="登记时间" width="140">
          <template #default="{ row }">{{ fmt(row.register_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="262" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" :icon="View" @click="openDetail(row)">详情</el-button>
            <el-tag v-if="markedRegIds.has(row.id)" size="small" type="danger" effect="light">已标识</el-tag>
            <el-button v-else link type="warning" :icon="Warning" @click="openMark(row)">禁忌</el-button>
            <el-button v-if="primaryAction(row)" link :type="primaryAction(row).type" @click="handlePrimary(row)">
              {{ primaryAction(row).label }}
            </el-button>
            <el-button v-if="row.status === 'REGISTERED'" link type="danger" :icon="Delete" @click="onDelete(row)" />
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无体检登记，点击右上角「新建登记」" :image-size="90" /></template>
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

    <!-- 新建登记 -->
    <el-dialog v-model="dialogVisible" title="新建体检登记" width="880px" top="6vh" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="98px">
        <div class="form-section-title">体检人员</div>
        <el-radio-group v-model="form.personMode" class="mode-switch" @change="onModeChange">
          <el-radio-button label="existing">选择已有人员</el-radio-button>
          <el-radio-button label="new">新建人员档案</el-radio-button>
        </el-radio-group>

        <template v-if="form.personMode === 'existing'">
          <el-form-item label="检索人员" required>
            <el-select
              v-model="form.person_id"
              filterable
              remote
              reserve-keyword
              placeholder="输入姓名 / 身份证 / 手机号检索"
              :remote-method="searchPersons"
              :loading="personLoading"
              class="full"
            >
              <el-option
                v-for="p in personOptions"
                :key="p.id"
                :label="`${p.name}（${p.id_card_no || '无证件'}）`"
                :value="p.id"
              />
            </el-select>
          </el-form-item>
          <el-alert v-if="selectedPerson" type="info" :closable="false" show-icon class="person-hint">
            <template #title>
              {{ selectedPerson.name }} · {{ selectedPerson.gender || '—' }} · {{ selectedPerson.phone || '无电话' }}
              <span v-if="selectedPerson.address"> · {{ selectedPerson.address }}</span>
            </template>
          </el-alert>
        </template>

        <template v-else>
          <el-row :gutter="16">
            <el-col :span="8">
              <el-form-item label="姓名" prop="person.name">
                <el-input v-model="form.person.name" placeholder="体检人姓名" />
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="性别">
                <el-select v-model="form.person.gender" class="full">
                  <el-option label="男" value="男" />
                  <el-option label="女" value="女" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="出生日期">
                <el-date-picker v-model="form.person.birth_date" type="date" value-format="YYYY-MM-DD" class="full" placeholder="选择日期" />
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="身份证号">
                <el-input v-model="form.person.id_card_no" placeholder="18 位身份证号" maxlength="18" />
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="联系电话">
                <el-input v-model="form.person.phone" placeholder="手机号码" />
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="民族">
                <el-input v-model="form.person.nation" placeholder="如 汉" />
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="文化程度">
                <el-input v-model="form.person.education" placeholder="如 大专" />
              </el-form-item>
            </el-col>
            <el-col :span="16">
              <el-form-item label="住址">
                <el-input v-model="form.person.address" placeholder="现居住地址" />
              </el-form-item>
            </el-col>
          </el-row>
          <div class="device-row">
            <el-button size="small" :icon="CreditCard" @click="mockReadIdCard">身份证读取（Mock 适配）</el-button>
            <el-button size="small" :icon="Camera" @click="mockPhoto">现场拍照（Mock 适配）</el-button>
            <span class="muted">读卡器 / 摄像头将在 P3 接入本地服务适配层</span>
          </div>
        </template>

        <div class="form-section-title">体检业务</div>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="体检类型" prop="exam_type">
              <el-select v-model="form.exam_type" class="full">
                <el-option v-for="(t, k) in examTypeMap" :key="k" :label="t" :value="k" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="体检套餐">
              <el-select v-model="form.package_id" clearable class="full" placeholder="选择套餐（决定分检项目）">
                <el-option v-for="p in packageOptions" :key="p.id" :label="`${p.package_name}（¥${p.price}）`" :value="p.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="证类">
              <el-select v-model="form.cert_type" clearable class="full" placeholder="健康证 / 培训证">
                <el-option v-for="c in certOptions" :key="c.id" :label="c.cert_type_name" :value="c.cert_type_code" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="单位名称">
              <el-input v-model="form.unit_name" placeholder="从业单位 / 集体单位" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="行业类别">
              <el-select v-model="form.industry_code" clearable class="full" placeholder="选择行业" @change="form.job_code = ''">
                <el-option v-for="i in industryOptions" :key="i.id" :label="i.industry_name" :value="i.industry_code" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="工种">
              <el-select v-model="form.job_code" clearable class="full" placeholder="选择工种">
                <el-option v-for="j in filteredJobs" :key="j.id" :label="j.job_name" :value="j.job_code" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="行政区域">
              <el-select v-model="form.region_code" clearable filterable class="full" placeholder="选择区域">
                <el-option v-for="r in regionOptions" :key="r.id" :label="r.region_name" :value="r.region_code" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="批次号">
              <el-input v-model="form.batch_no" placeholder="集体体检批次（可选）" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="特殊说明、既往病史等" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSubmit">确认登记</el-button>
      </template>
    </el-dialog>

    <!-- 批量导入登记 -->
    <el-dialog v-model="importVisible" title="批量导入体检登记" width="760px" top="6vh" destroy-on-close>
      <div v-loading="importing">
        <el-alert type="info" :closable="false" show-icon class="import-tip">
          <template #title>请先下载标准模板按列填写（含编码对照）；系统按身份证复用人员档案，逐行导入，单行失败不影响其它行。</template>
        </el-alert>
        <div class="import-actions">
          <el-button :icon="Download" @click="downloadTemplate">下载导入模板</el-button>
          <el-upload
            drag
            :show-file-list="false"
            :before-upload="beforeUpload"
            :http-request="doUpload"
            accept=".xlsx"
            class="import-upload"
          >
            <el-icon class="el-icon--upload"><Upload /></el-icon>
            <div class="el-upload__text">拖拽 .xlsx 到此处，或<em>点击选择文件</em></div>
          </el-upload>
        </div>

        <div v-if="importResult" class="import-result">
          <el-alert
            :title="`导入完成：成功 ${importResult.success} 条，失败 ${importResult.failed} 条`"
            :type="importResult.failed ? 'warning' : 'success'"
            :closable="false"
            show-icon
          />
          <el-table :data="importResult.results || []" size="small" max-height="260" class="inner-table">
            <el-table-column prop="row" label="行号" width="64" align="center" />
            <el-table-column prop="name" label="姓名" width="110" show-overflow-tooltip />
            <el-table-column label="结果" width="90" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'success' ? 'success' : row.status === 'valid' ? 'info' : 'danger'">
                  {{ row.status === 'success' ? '成功' : row.status === 'valid' ? '预检通过' : '失败' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="reg_no" label="登记号" width="150">
              <template #default="{ row }">{{ row.reg_no || '—' }}</template>
            </el-table-column>
            <el-table-column prop="message" label="说明" min-width="220" show-overflow-tooltip />
          </el-table>
        </div>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">关闭</el-button>
        <el-button type="primary" @click="importVisible = false; load()">完成并刷新列表</el-button>
      </template>
    </el-dialog>

    <!-- 登记详情抽屉 -->
    <el-drawer v-model="detailVisible" title="体检登记详情" size="680px" destroy-on-close>
      <div v-if="detail" class="detail-wrap">
        <div class="detail-head">
          <div>
            <div class="detail-no">{{ detail.reg_no }}</div>
            <div class="detail-sub">{{ detail.exam_type_text }} · {{ detail.person?.name || '—' }}</div>
          </div>
          <el-tag :type="statusTagType(detail.status)" size="large" effect="dark">{{ detail.status_text }}</el-tag>
        </div>

        <el-steps :active="stepActive" align-center finish-status="success" class="detail-steps">
          <el-step title="登记" />
          <el-step title="收费" />
          <el-step title="分检" />
          <el-step title="科室检查" />
          <el-step title="总检审核" />
          <el-step title="出具报告" />
        </el-steps>

        <div class="detail-section">
          <div class="detail-section-title">人员与业务信息</div>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="姓名">{{ detail.person?.name || '—' }}</el-descriptions-item>
            <el-descriptions-item label="性别">{{ detail.person?.gender || '—' }}</el-descriptions-item>
            <el-descriptions-item label="身份证">{{ detail.person?.id_card_no || '—' }}</el-descriptions-item>
            <el-descriptions-item label="联系电话">{{ detail.person?.phone || '—' }}</el-descriptions-item>
            <el-descriptions-item label="单位">{{ detail.unit_name || '—' }}</el-descriptions-item>
            <el-descriptions-item label="套餐">{{ detail.package_id ? packageName(detail.package_id) : '—' }}</el-descriptions-item>
            <el-descriptions-item label="行业 / 工种">{{ codeName(industryOptions, detail.industry_code, 'industry_code', 'industry_name') }} / {{ codeName(jobOptions, detail.job_code, 'job_code', 'job_name') }}</el-descriptions-item>
            <el-descriptions-item label="区域 / 证类">{{ codeName(regionOptions, detail.region_code, 'region_code', 'region_name') }} / {{ codeName(certOptions, detail.cert_type, 'cert_type_code', 'cert_type_name') }}</el-descriptions-item>
            <el-descriptions-item label="批次号">{{ detail.batch_no || '—' }}</el-descriptions-item>
            <el-descriptions-item label="登记时间">{{ fmt(detail.register_at) }}</el-descriptions-item>
            <el-descriptions-item label="住址" :span="2">{{ detail.person?.address || '—' }}</el-descriptions-item>
            <el-descriptions-item label="备注" :span="2">{{ detail.remark || '—' }}</el-descriptions-item>
          </el-descriptions>
        </div>

        <div class="detail-section">
          <div class="detail-section-title">问诊与病史（既往 / 家族 / 职业史 / 问诊）</div>
          <div class="medical-add">
            <el-select v-model="medicalForm.record_type" size="small" class="medical-type">
              <el-option v-for="t in medicalTypeOptions" :key="t.value" :label="t.label" :value="t.value" />
            </el-select>
            <el-input v-model="medicalForm.content" type="textarea" :rows="2" placeholder="录入既往病史、家族史、职业史或问诊要点，保存后随登记单归档" />
            <el-button type="primary" size="small" :loading="medicalSaving" @click="saveMedical">保存</el-button>
          </div>
          <el-table :data="medicalList" v-loading="medicalLoading" size="small" class="inner-table">
            <el-table-column label="类型" width="104" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="medicalTagType(row.record_type)">{{ medicalTypeText(row.record_type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="content" label="内容" min-width="220" show-overflow-tooltip />
            <el-table-column label="记录人" width="100">
              <template #default="{ row }">{{ row.doctor_name || row.created_by || '—' }}</template>
            </el-table-column>
            <el-table-column label="时间" width="140">
              <template #default="{ row }">{{ fmt(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="62" align="center">
              <template #default="{ row }">
                <el-button link type="danger" size="small" @click="removeMedical(row)">删除</el-button>
              </template>
            </el-table-column>
            <template #empty><span class="muted">暂无问诊 / 病史记录</span></template>
          </el-table>
        </div>

        <div v-if="detail.charge" class="detail-section">
          <div class="detail-section-title">收费信息</div>
          <el-descriptions :column="3" border size="small">
            <el-descriptions-item label="收费单号">{{ detail.charge.charge_no }}</el-descriptions-item>
            <el-descriptions-item label="应收 / 实收">¥{{ detail.charge.total_amount }} / ¥{{ detail.charge.paid_amount }}</el-descriptions-item>
            <el-descriptions-item label="支付方式">{{ detail.charge.pay_type }}</el-descriptions-item>
            <el-descriptions-item label="发票号">{{ detail.charge.invoice_no || '—' }}</el-descriptions-item>
            <el-descriptions-item label="收费时间">{{ fmt(detail.charge.charge_at) }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag size="small" :type="detail.charge.status === 'PAID' ? 'success' : 'info'">
                {{ detail.charge.status === 'PAID' ? '已收费' : '已退费' }}
              </el-tag>
            </el-descriptions-item>
          </el-descriptions>
          <el-table :data="detail.charge_items" size="small" class="inner-table">
            <el-table-column prop="item_name" label="收费项目" min-width="160" />
            <el-table-column prop="qty" label="数量" width="80" align="center" />
            <el-table-column prop="price" label="单价" width="100" align="right" />
            <el-table-column prop="amount" label="金额" width="100" align="right" />
          </el-table>
        </div>

        <div v-if="detail.orders && detail.orders.length" class="detail-section">
          <div class="detail-section-title">科室指引单（{{ detail.orders.length }} 项）</div>
          <el-table :data="detail.orders" size="small" class="inner-table">
            <el-table-column type="index" label="#" width="48" align="center" />
            <el-table-column prop="dept_name" label="科室" width="130" />
            <el-table-column prop="item_name" label="检查项目" min-width="160" />
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="orderTagType(row.status)">{{ orderStatusText(row.status) }}</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div v-if="detail.results && detail.results.length" class="detail-section">
          <div class="detail-section-title">科室检查结果（{{ detail.results.length }} 项）</div>
          <el-table :data="detail.results" size="small" class="inner-table">
            <el-table-column prop="dept_name" label="科室" width="120" />
            <el-table-column prop="item_name" label="项目" min-width="140" />
            <el-table-column label="结果" min-width="130">
              <template #default="{ row }">
                <span>{{ row.result_value || (row.result_num != null ? row.result_num : '—') }}</span>
                <span v-if="row.unit && row.result_num != null" class="muted"> {{ row.unit }}</span>
              </template>
            </el-table-column>
            <el-table-column label="参考范围" width="120">
              <template #default="{ row }">{{ row.reference_range || '—' }}</template>
            </el-table-column>
            <el-table-column label="异常" width="70" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.is_abnormal" size="small" type="danger">异常</el-tag>
                <span v-else class="muted">正常</span>
              </template>
            </el-table-column>
            <el-table-column prop="exam_at" label="检查时间" width="140">
              <template #default="{ row }">{{ fmt(row.exam_at) }}</template>
            </el-table-column>
          </el-table>
        </div>

        <div v-if="detail.report" class="detail-section">
          <div class="detail-section-title">总检报告</div>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="报告编号">{{ detail.report.report_no }}</el-descriptions-item>
            <el-descriptions-item label="总体结论">
              <el-tag size="small" :type="overallTagType(detail.report.overall_result)">{{ overallText(detail.report.overall_result) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="报告状态">{{ reportStatusText(detail.report.report_status) }}</el-descriptions-item>
            <el-descriptions-item label="审核时间">{{ fmt(detail.report.audit_at) }}</el-descriptions-item>
            <el-descriptions-item label="主检意见" :span="2">{{ detail.report.chief_opinion || '—' }}</el-descriptions-item>
          </el-descriptions>
        </div>

        <div class="drawer-footer">
          <el-tag v-if="detailMarked" type="danger" effect="light" class="mark-tag">已入禁忌黑名单</el-tag>
          <el-button v-else type="warning" plain :icon="Warning" @click="openMark(detail, true)">禁忌标识</el-button>
          <el-button :icon="Printer" @click="printGuide(detail)">打印体检指引单</el-button>
          <el-button v-if="detail.status === 'AUDITED'" type="success" @click="issueReport">出具体检报告</el-button>
          <el-button v-if="primaryAction(detail)" :type="primaryAction(detail).type" @click="handlePrimary(detail)">
            {{ primaryAction(detail).label }}
          </el-button>
        </div>
      </div>
    </el-drawer>

    <BlacklistMarkDialog
      v-model="markVisible"
      :reg-id="markRegId"
      :person="markPerson"
      source="REG"
      title="登记环节 · 禁忌标识"
      @success="onMarked"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Camera, CreditCard, Delete, Download, Plus, Printer, RefreshLeft, Search, Upload, View, Warning } from '@element-plus/icons-vue'
import { blacklistApi, importApi, medicalApi, personApi, regApi } from '../../api/biz'
import { certTypesApi, industriesApi, jobsApi, packagesApi, regionsApi } from '../../api/baseData'
import BlacklistMarkDialog from '../../components/BlacklistMarkDialog.vue'

const router = useRouter()
const route = useRoute()

const examTypeMap = { GENERAL: '普通体检', PRACTITIONER: '从业人员健康检查', OCCUPATIONAL: '职业健康检查', INDUSTRY: '工矿体检' }
const statusMap = {
  REGISTERED: '已登记', CHARGED: '已收费', ASSIGNED: '已分检', EXAMINING: '检查中',
  PENDING_AUDIT: '待总检', AUDITED: '已审核', REPORTED: '已出报告', CERTIFIED: '已发证',
  RECHECK: '复查', TRANSFER: '调离', CLOSED: '已关闭',
}
const overallMap = { PASS: '合格', FAIL: '不合格', RECHECK: '复查', TRANSFER: '调离' }

const loading = ref(false)
const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = reactive({ keyword: '', status: '', exam_type: '' })

const packageOptions = ref([])
const regionOptions = ref([])
const industryOptions = ref([])
const jobOptions = ref([])
const certOptions = ref([])

const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref(null)
const form = reactive({
  personMode: 'existing',
  person_id: null,
  person: { name: '', gender: '男', birth_date: '', id_card_no: '', nation: '', education: '', phone: '', address: '' },
  exam_type: 'PRACTITIONER',
  package_id: null,
  unit_name: '',
  industry_code: '',
  job_code: '',
  region_code: '',
  cert_type: '',
  batch_no: '',
  remark: '',
})
const rules = {
  exam_type: [{ required: true, message: '请选择体检类型', trigger: 'change' }],
}

const personLoading = ref(false)
const personOptions = ref([])

const detailVisible = ref(false)
const detail = ref(null)

const medicalList = ref([])
const medicalLoading = ref(false)
const medicalSaving = ref(false)
const medicalForm = reactive({ record_type: 'HISTORY', content: '' })
const medicalTypeOptions = [
  { value: 'HISTORY', label: '既往病史' },
  { value: 'FAMILY', label: '家族史' },
  { value: 'OCCUPATIONAL', label: '职业史' },
  { value: 'INQUIRY', label: '问诊记录' },
]
function medicalTypeText(t) {
  return medicalTypeOptions.find((x) => x.value === t)?.label || t || '—'
}
function medicalTagType(t) {
  return { HISTORY: 'danger', FAMILY: 'warning', OCCUPATIONAL: 'primary', INQUIRY: 'success' }[t] || 'info'
}

const filteredJobs = computed(() => {
  if (!form.industry_code) return jobOptions.value
  return jobOptions.value.filter((j) => j.industry_code === form.industry_code)
})
const selectedPerson = computed(() => personOptions.value.find((p) => p.id === form.person_id) || null)
const stepActive = computed(() => {
  const map = { REGISTERED: 0, CHARGED: 1, ASSIGNED: 2, EXAMINING: 3, PENDING_AUDIT: 4, AUDITED: 4, REPORTED: 5, CERTIFIED: 5 }
  return map[detail.value?.status] ?? 0
})

function fmt(v) {
  return v ? String(v).replace('T', ' ').slice(0, 16) : '—'
}
function statusTagType(s) {
  return { REGISTERED: 'info', CHARGED: 'warning', ASSIGNED: 'primary', EXAMINING: 'warning', PENDING_AUDIT: 'danger', AUDITED: 'primary', REPORTED: 'success', CERTIFIED: 'success', RECHECK: 'danger', TRANSFER: 'warning', CLOSED: 'info' }[s] || 'info'
}
function orderTagType(s) {
  return { PENDING: 'info', DONE: 'success', SKIP: 'warning' }[s] || 'info'
}
function orderStatusText(s) {
  return { PENDING: '待检', DONE: '已检', SKIP: '跳过' }[s] || s
}
function overallTagType(s) {
  return { PASS: 'success', FAIL: 'danger', RECHECK: 'warning', TRANSFER: 'warning' }[s] || 'info'
}
function overallText(s) { return overallMap[s] || s || '—' }
function reportStatusText(s) {
  return { DRAFT: '草稿', AUDITED: '已审核', PRINTED: '已打印', PICKED: '已领取' }[s] || s || '—'
}
function codeName(options, code, codeKey, nameKey) {
  if (!code) return '—'
  return options.find((o) => o[codeKey] === code)?.[nameKey] || code
}
function packageName(id) {
  return packageOptions.value.find((p) => p.id === id)?.package_name || `#${id}`
}

async function load() {
  loading.value = true
  try {
    const data = await regApi.list({
      page: page.value, page_size: pageSize.value,
      keyword: query.keyword || undefined,
      status: query.status || undefined,
      exam_type: query.exam_type || undefined,
    })
    list.value = data.list || []
    total.value = data.total || 0
  } catch (e) { /* 拦截器已提示 */ } finally {
    loading.value = false
  }
}
function onSearch() { page.value = 1; load() }
function onReset() {
  query.keyword = ''; query.status = ''; query.exam_type = ''
  page.value = 1; load()
}
function onPage(p) { page.value = p; load() }
function onSize(s) { pageSize.value = s; page.value = 1; load() }

async function loadBaseData() {
  const [pk, rg, ind, jb, ct] = await Promise.allSettled([
    packagesApi.list({ page: 1, page_size: 200 }),
    regionsApi.list({ page: 1, page_size: 500 }),
    industriesApi.list({ page: 1, page_size: 200 }),
    jobsApi.list({ page: 1, page_size: 500 }),
    certTypesApi.list({ page: 1, page_size: 100 }),
  ])
  const pick = (r) => (r.status === 'fulfilled' ? (Array.isArray(r.value) ? r.value : r.value.list || []) : [])
  packageOptions.value = pick(pk)
  regionOptions.value = pick(rg)
  industryOptions.value = pick(ind)
  jobOptions.value = pick(jb)
  certOptions.value = pick(ct)
}

async function searchPersons(kw) {
  personLoading.value = true
  try {
    const data = await personApi.list({ page: 1, page_size: 20, keyword: kw || undefined })
    personOptions.value = data.list || []
  } catch (e) { /* ignore */ } finally {
    personLoading.value = false
  }
}

function onModeChange() {
  form.person_id = null
  form.person = { name: '', gender: '男', birth_date: '', id_card_no: '', nation: '', education: '', phone: '', address: '' }
}
function openCreate() {
  Object.assign(form, {
    personMode: 'existing', person_id: null,
    person: { name: '', gender: '男', birth_date: '', id_card_no: '', nation: '', education: '', phone: '', address: '' },
    exam_type: 'PRACTITIONER', package_id: null, unit_name: '', industry_code: '', job_code: '',
    region_code: '', cert_type: '', batch_no: '', remark: '',
  })
  personOptions.value = []
  searchPersons('')
  dialogVisible.value = true
}
function mockReadIdCard() {
  ElMessage.info('身份证读卡器适配层将在 P3 接入，当前请手动录入或选择已有人员')
}
function mockPhoto() {
  ElMessage.info('现场摄像头采集将在 P3 接入，当前可先完成登记')
}

async function onSubmit() {
  if (form.personMode === 'existing' && !form.person_id) {
    ElMessage.warning('请检索并选择已有体检人员')
    return
  }
  if (form.personMode === 'new' && !form.person.name.trim()) {
    ElMessage.warning('请填写体检人员姓名')
    return
  }
  await formRef.value.validate().catch(() => Promise.reject(new Error('校验未通过')))
  saving.value = true
  try {
    const payload = {
      exam_type: form.exam_type,
      package_id: form.package_id || null,
      unit_name: form.unit_name || null,
      industry_code: form.industry_code || null,
      job_code: form.job_code || null,
      region_code: form.region_code || null,
      cert_type: form.cert_type || null,
      batch_no: form.batch_no || null,
      remark: form.remark || null,
    }
    if (form.personMode === 'existing') payload.person_id = form.person_id
    else payload.person = { ...form.person }
    const res = await regApi.create(payload)
    ElMessage.success(`登记成功，登记号 ${res.reg_no}`)
    dialogVisible.value = false
    page.value = 1
    load()
  } catch (e) { /* 拦截器已提示 */ } finally {
    saving.value = false
  }
}

const markVisible = ref(false)
const markRegId = ref(null)
const markPerson = ref({})
const markedRegIds = ref(new Set())
const detailMarked = ref(false)

async function loadMarkedRegs() {
  try {
    const data = await blacklistApi.list({ status: 'ACTIVE', page: 1, page_size: 1000 })
    markedRegIds.value = new Set((data.list || []).map((r) => r.reg_id).filter(Boolean))
  } catch (e) { /* ignore */ }
}

async function loadDetailMarked(regId) {
  try {
    const data = await blacklistApi.list({ reg_id: regId, status: 'ACTIVE', page: 1, page_size: 50 })
    detailMarked.value = (data.total || 0) > 0
  } catch (e) { detailMarked.value = false }
}

async function openMark(row, fromDetail = false) {
  let person = {}
  if (fromDetail && detail.value) {
    person = detail.value.person || {}
  } else {
    try {
      const d = await regApi.get(row.id)
      person = d.person || {}
    } catch (e) { person = {} }
  }
  markRegId.value = row.id
  markPerson.value = person
  markVisible.value = true
}

function onMarked() {
  loadMarkedRegs()
  if (detail.value) loadDetailMarked(detail.value.id)
}

async function openDetail(row) {
  try {
    detail.value = await regApi.get(row.id)
    detailVisible.value = true
    loadMedical(row.id)
    loadDetailMarked(row.id)
  } catch (e) { /* ignore */ }
}

async function loadMedical(regId) {
  medicalLoading.value = true
  try {
    const data = await medicalApi.list({ reg_id: regId, page: 1, page_size: 200 })
    medicalList.value = data.list || []
  } catch (e) { /* ignore */ } finally {
    medicalLoading.value = false
  }
}

async function saveMedical() {
  if (!detail.value) return
  const content = medicalForm.content.trim()
  if (!content) { ElMessage.warning('请填写记录内容'); return }
  medicalSaving.value = true
  try {
    await medicalApi.create({
      reg_id: detail.value.id,
      person_id: detail.value.person?.id || null,
      record_type: medicalForm.record_type,
      content,
    })
    ElMessage.success('问诊记录已保存')
    medicalForm.content = ''
    await loadMedical(detail.value.id)
  } catch (e) { /* 拦截器已提示 */ } finally {
    medicalSaving.value = false
  }
}

async function removeMedical(row) {
  try {
    await ElMessageBox.confirm(`确认删除该条「${medicalTypeText(row.record_type)}」记录？`, '删除确认', { type: 'warning' })
    await medicalApi.remove(row.id)
    ElMessage.success('已删除')
    if (detail.value) await loadMedical(detail.value.id)
  } catch (e) { /* 取消或失败 */ }
}

function primaryAction(row) {
  switch (row.status) {
    case 'REGISTERED': return { label: '去收费', type: 'primary', to: '/business/charge' }
    case 'CHARGED': return { label: '去分检', type: 'primary', to: '/business/triage' }
    case 'ASSIGNED':
    case 'EXAMINING': return { label: '去科室检查', type: 'primary', to: '/business/exam' }
    case 'PENDING_AUDIT': return { label: '去总检审核', type: 'danger', to: '/business/audit' }
    case 'AUDITED': return { label: '出具报告', type: 'success', act: 'issue' }
    case 'REPORTED':
    case 'CERTIFIED': return { label: '查看报告', type: 'success', to: '/business/audit' }
    default: return null
  }
}
async function handlePrimary(row) {
  const act = primaryAction(row)
  if (!act) return
  if (act.act === 'issue') return issueReport()
  router.push({ path: act.to, query: { reg_id: row.id } })
}

async function issueReport() {
  if (!detail.value) return
  try {
    await ElMessageBox.confirm(`确认出具登记单「${detail.value.reg_no}」的体检报告？出具后可打印。`, '出具报告', { type: 'success' })
    await regApi.issueReport(detail.value.id)
    ElMessage.success('报告已出具')
    detail.value = await regApi.get(detail.value.id)
    load()
  } catch (e) { /* 取消或失败 */ }
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除登记单「${row.reg_no}」？仅未收费登记可删除。`, '删除确认', { type: 'warning' })
    await regApi.remove(row.id)
    ElMessage.success('删除成功')
    load()
  } catch (e) { /* 取消或失败 */ }
}

// ============================ 批量导入 ============================
const importVisible = ref(false)
const importing = ref(false)
const importResult = ref(null)

function openImport() {
  importResult.value = null
  importVisible.value = true
}

async function downloadTemplate() {
  try {
    const blob = await importApi.downloadTemplate()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = '体检登记导入模板.xlsx'
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (e) { /* 拦截器已提示 */ }
}

function beforeUpload(file) {
  if (!/\.xlsx$/i.test(file.name)) {
    ElMessage.warning('仅支持 .xlsx 格式文件')
    return false
  }
  return true
}

async function doUpload({ file }) {
  importing.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await importApi.upload(fd)
    importResult.value = res
    if (res.success > 0) load()
  } catch (e) { /* 拦截器已提示 */ } finally {
    importing.value = false
  }
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))
}
function printGuide(d) {
  if (!d || !d.id) {
    ElMessage.warning('缺少登记单，无法打印指引单')
    return
  }
  // P3-2：升级为独立 A4 指引单页（含 Code128 条码、按科室分组、打印样式）
  router.push(`/business/guide-sheet?reg_id=${d.id}`)
}

onMounted(async () => {
  loadBaseData()
  await load()
  loadMarkedRegs()
  if (route.query.import === '1') openImport()
  if (route.query.reg_id) {
    try {
      detail.value = await regApi.get(Number(route.query.reg_id))
      detailVisible.value = true
    } catch (e) { /* ignore */ }
  }
})
</script>

<style scoped>
.table-card { padding-bottom: 16px; }
.header-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.search-input { width: 210px; }
.filter-select { width: 150px; }
.status-pills { margin: 14px 0 4px; }
.appt-table { margin-top: 10px; }
.pager { display: flex; justify-content: flex-end; padding: 16px 18px 0; }
.full { width: 100%; }
.muted { color: var(--el-text-color-secondary); font-size: 12px; }
.import-tip { margin-bottom: 14px; }
.import-actions { display: flex; flex-direction: column; gap: 14px; }
.import-upload { width: 100%; }
.import-upload :deep(.el-upload-dragger) { width: 100%; }
.import-result { margin-top: 16px; }
.import-result .inner-table { margin-top: 10px; }
.mode-switch { margin-bottom: 14px; }
.person-hint { margin-bottom: 14px; }
.device-row { display: flex; align-items: center; gap: 10px; margin: 2px 0 6px 98px; }
.form-section-title {
  font-size: 14px; font-weight: 700; color: var(--el-color-primary);
  border-left: 3px solid var(--el-color-primary); padding-left: 10px; margin: 18px 0 14px;
}
.form-section-title:first-child { margin-top: 4px; }
.detail-head { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 18px; }
.detail-no { font-size: 20px; font-weight: 700; letter-spacing: 1px; color: var(--el-text-color-primary); }
.detail-sub { font-size: 13px; color: var(--el-text-color-secondary); margin-top: 4px; }
.detail-steps { margin: 6px 4px 22px; }
.detail-section { margin-bottom: 22px; }
.detail-section-title {
  font-size: 13px; font-weight: 700; margin-bottom: 10px;
  padding-left: 9px; border-left: 3px solid var(--el-color-primary); color: var(--el-text-color-primary);
}
.inner-table { margin-top: 10px; }
.medical-add { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 10px; }
.medical-add .medical-type { width: 132px; flex: none; }
.medical-add .el-textarea { flex: 1; }
.medical-add .el-button { flex: none; }
.drawer-footer { display: flex; gap: 10px; justify-content: flex-end; margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--el-border-color-lighter); }
</style>
