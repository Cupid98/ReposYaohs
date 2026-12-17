import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '../layouts/MainLayout.vue'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { title: '登录', public: true },
  },
  {
    path: '/',
    component: MainLayout,
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', name: 'Dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '工作台', perm: 'dashboard:view' } },

      { path: 'business/appointment', name: 'Appointment', component: () => import('../views/business/Appointment.vue'), meta: { title: '体检登记', perm: 'business:appointment' } },
      { path: 'business/charge', name: 'Charge', component: () => import('../views/business/Charge.vue'), meta: { title: '收费管理', perm: 'business:charge' } },
      { path: 'business/triage', name: 'Triage', component: () => import('../views/business/Triage.vue'), meta: { title: '分诊叫号', perm: 'business:triage' } },
      { path: 'business/exam', name: 'Exam', component: () => import('../views/business/Exam.vue'), meta: { title: '科室检查', perm: 'business:exam' } },
      { path: 'business/audit', name: 'Audit', component: () => import('../views/business/Audit.vue'), meta: { title: '总检审核', perm: 'business:audit' } },
      { path: 'business/report-preview', name: 'ReportPreview', component: () => import('../views/business/ReportPreview.vue'), meta: { title: '体检报告预览', perm: 'business:audit' } },
      { path: 'business/cert-print', name: 'CertPrint', component: () => import('../views/business/CertPrint.vue'), meta: { title: '证件打印', perm: 'business:audit' } },
      { path: 'business/guide-sheet', name: 'GuideSheet', component: () => import('../views/business/GuideSheet.vue'), meta: { title: '体检指引单', perm: 'business:appointment' } },
      { path: 'business/blacklist', name: 'Blacklist', component: () => import('../views/business/Blacklist.vue'), meta: { title: '禁忌黑名单', perm: 'business:audit' } },

      { path: 'report', name: 'Report', component: () => import('../views/Report/Stats.vue'), meta: { title: '报表统计', perm: 'report:view' } },

      { path: 'setting/package', name: 'Package', component: () => import('../views/setting/PackageManage.vue'), meta: { title: '套餐维护', perm: 'setting:package' } },
      { path: 'setting/item', name: 'Item', component: () => import('../views/setting/ItemManage.vue'), meta: { title: '项目维护', perm: 'setting:item' } },
      { path: 'setting/dept', name: 'Dept', component: () => import('../views/setting/DeptManage.vue'), meta: { title: '科室维护', perm: 'setting:dept' } },
      { path: 'setting/staff', name: 'Staff', component: () => import('../views/setting/StaffManage.vue'), meta: { title: '人员管理', perm: 'system:user' } },
      { path: 'setting/security', name: 'SecuritySetting', component: () => import('../views/setting/SecuritySetting.vue'), meta: { title: '安全设置', perm: 'system:user' } },
      { path: 'setting/region', name: 'Region', component: () => import('../views/setting/RegionManage.vue'), meta: { title: '行政区域', perm: 'setting:region' } },
      { path: 'setting/industry', name: 'Industry', component: () => import('../views/setting/IndustryManage.vue'), meta: { title: '行业工种', perm: 'setting:industry' } },
      { path: 'setting/cert', name: 'Cert', component: () => import('../views/setting/CertManage.vue'), meta: { title: '证类与编号', perm: 'setting:cert' } },
      { path: 'setting/dict', name: 'DictManage', component: () => import('../views/DictManage.vue'), meta: { title: '数字字典', perm: 'setting:dict' } },
      { path: 'setting/icd', name: 'DiseaseCode', component: () => import('../views/DiseaseCode.vue'), meta: { title: '疾病编码', perm: 'setting:icd' } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 全局前置守卫：登录态 + 菜单权限（后端接口兜底鉴权）
router.beforeEach((to) => {
  const auth = useAuthStore()

  if (to.meta?.public) {
    if (auth.isLoggedIn && to.path === '/login') return { path: '/dashboard' }
    return true
  }

  if (!auth.isLoggedIn) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }

  if (to.meta?.perm && !auth.hasPerm(to.meta.perm)) {
    return { path: '/dashboard' }
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 体检康` : '体检康 · 体检管理系统'
})

export default router
