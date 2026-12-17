<template>
  <div class="layout">
    <!-- 左侧导航 -->
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark"><el-icon><Plus /></el-icon></div>
        <div class="brand-text">
          <div class="brand-name font-serif">体检康</div>
          <div class="brand-sub">体检管理系统</div>
        </div>
      </div>

      <el-menu
        class="side-menu"
        router
        :default-active="route.path"
        background-color="transparent"
        :text-color="menuTextColor"
        :active-text-color="menuActiveColor"
      >
        <template v-for="m in visibleMenus" :key="m.index">
          <el-sub-menu v-if="m.children && m.children.length" :index="m.index">
            <template #title>
              <el-icon><component :is="m.icon" /></el-icon><span>{{ m.title }}</span>
            </template>
            <el-menu-item v-for="c in m.children" :key="c.index" :index="c.index">
              {{ c.title }}
            </el-menu-item>
          </el-sub-menu>
          <el-menu-item v-else :index="m.index">
            <el-icon><component :is="m.icon" /></el-icon><span>{{ m.title }}</span>
          </el-menu-item>
        </template>
      </el-menu>

      <div class="sidebar-footer">
        <div class="date-card">
          <div class="date-label">系统日期</div>
          <div class="date-value num">{{ today }}</div>
          <div class="date-status"><span class="dot"></span>系统运行正常</div>
        </div>
      </div>
    </aside>

    <!-- 右侧主区 -->
    <div class="main-area">
      <header class="topbar">
        <div class="topbar-left">
          <div class="page-heading">
            <h1 class="page-title font-serif">{{ route.meta.title || '工作台' }}</h1>
            <div class="breadcrumb">体检康 / {{ route.meta.title || '工作台' }}</div>
          </div>
        </div>

        <div class="topbar-right">
          <el-input
            v-model="keyword"
            class="search-box"
            placeholder="搜索姓名 / 体检号 / 套餐"
            :prefix-icon="Search"
            clearable
            @keyup.enter="onSearch"
          />
          <el-radio-group v-model="theme" size="small" class="theme-switch" @change="applyTheme">
            <el-radio-button value="light">亮色</el-radio-button>
            <el-radio-button value="gray">灰色</el-radio-button>
            <el-radio-button value="eye">护眼</el-radio-button>
          </el-radio-group>
          <el-badge :is-dot="true" class="bell">
            <el-icon :size="20"><Bell /></el-icon>
          </el-badge>
          <el-dropdown trigger="click" @command="onCommand">
            <div class="user-box">
              <div class="avatar">{{ auth.avatarText }}</div>
              <div class="user-meta">
                <div class="user-name">{{ auth.displayName }}</div>
                <div class="user-role">{{ auth.roleText }}</div>
              </div>
              <el-icon class="arrow"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">个人中心</el-dropdown-item>
                <el-dropdown-item command="password">修改密码</el-dropdown-item>
                <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>

    <!-- 空闲自动锁屏遮罩（teleport 到 body，不卸载路由视图，保留操作现场） -->
    <LockScreen />
  </div>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'
import LockScreen from '../components/LockScreen.vue'
import { useIdleLock } from '../composables/useIdleLock'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const keyword = ref('')

// 空闲自动锁屏：挂载启动监听，卸载时清理
const { start: startIdleLock, stop: stopIdleLock } = useIdleLock()
onMounted(startIdleLock)
onUnmounted(stopIdleLock)

/* ---------- 菜单配置（perm 与后端权限码一致；admin 全放行） ---------- */
const menuConfig = [
  { index: '/dashboard', title: '工作台', icon: 'Odometer', perm: 'dashboard:view' },
  {
    index: 'business', title: '体检业务', icon: 'Briefcase', perm: 'business:appointment',
    children: [
      { index: '/business/appointment', title: '预约登记', perm: 'business:appointment' },
      { index: '/business/charge', title: '收费管理', perm: 'business:charge' },
      { index: '/business/triage', title: '分诊叫号', perm: 'business:triage' },
      { index: '/business/exam', title: '科室检查', perm: 'business:exam' },
      { index: '/business/audit', title: '总检审核', perm: 'business:audit' },
      { index: '/business/cert-print', title: '证件打印', perm: 'business:audit' },
      { index: '/business/blacklist', title: '禁忌黑名单', perm: 'business:audit' },
    ],
  },
  { index: '/report', title: '报表统计', icon: 'TrendCharts', perm: 'report:view' },
  {
    index: 'setting', title: '维护设置', icon: 'Setting', perm: 'setting:dict',
    children: [
      { index: '/setting/package', title: '套餐维护', perm: 'setting:package' },
      { index: '/setting/item', title: '项目维护', perm: 'setting:item' },
      { index: '/setting/dept', title: '科室维护', perm: 'setting:dept' },
      { index: '/setting/staff', title: '人员管理', perm: 'system:user' },
      { index: '/setting/security', title: '安全设置', perm: 'system:user' },
      { index: '/setting/region', title: '行政区域', perm: 'setting:region' },
      { index: '/setting/industry', title: '行业工种', perm: 'setting:industry' },
      { index: '/setting/cert', title: '证类与编号', perm: 'setting:cert' },
      { index: '/setting/dict', title: '数字字典', perm: 'setting:dict' },
      { index: '/setting/icd', title: '疾病编码', perm: 'setting:icd' },
    ],
  },
]

const visibleMenus = computed(() =>
  menuConfig
    .map((m) => {
      if (m.children) {
        const children = m.children.filter((c) => auth.hasPerm(c.perm))
        return children.length ? { ...m, children } : null
      }
      return auth.hasPerm(m.perm) ? m : null
    })
    .filter(Boolean),
)

/* ---------- 主题切换：URL ?theme= 优先，其次 localStorage，默认亮色 ---------- */
const THEME_KEY = 'tjk-theme'
const THEME_OPTIONS = ['light', 'gray', 'eye']

function resolveInitialTheme() {
  const q = route.query.theme
  if (q && THEME_OPTIONS.includes(q)) return q
  try {
    const saved = localStorage.getItem(THEME_KEY)
    if (saved && THEME_OPTIONS.includes(saved)) return saved
  } catch (e) { /* 隐私模式等场景忽略 */ }
  return 'light'
}

const theme = ref(resolveInitialTheme())
// 挂载前即写入，避免首帧闪烁
document.documentElement.setAttribute('data-theme', theme.value)

function applyTheme(value) {
  const next = THEME_OPTIONS.includes(value) ? value : 'light'
  theme.value = next
  document.documentElement.setAttribute('data-theme', next)
  try { localStorage.setItem(THEME_KEY, next) } catch (e) { /* 忽略持久化失败 */ }
}

// el-menu 文字色随主题微调（侧栏均为深色底，使用白色系）
const menuTextColor = computed(() => {
  if (theme.value === 'gray') return 'rgba(255,255,255,0.68)'
  if (theme.value === 'eye') return 'rgba(255,255,255,0.78)'
  return 'rgba(255,255,255,0.72)'
})
const menuActiveColor = computed(() => {
  if (theme.value === 'gray') return '#f5f6f7'
  if (theme.value === 'eye') return '#f4f9ee'
  return '#f0e2c2'
})

function onSearch() {
  if (keyword.value.trim()) ElMessage.info(`搜索：${keyword.value.trim()}（业务检索待接入）`)
}

async function onCommand(command) {
  if (command === 'logout') {
    await auth.logout()
    ElMessage.success('已退出登录')
    router.replace('/login')
  } else if (command === 'profile') {
    ElMessage.info('个人中心待接入')
  } else if (command === 'password') {
    ElMessage.info('修改密码待接入')
  }
}

const today = computed(() => {
  const d = new Date()
  const week = ['日', '一', '二', '三', '四', '五', '六'][d.getDay()]
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} 星期${week}`
})
</script>

<style scoped>
.layout { display: flex; height: 100vh; overflow: hidden; }

/* 侧边栏 */
.sidebar {
  width: 236px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--c-sidebar-grad);
  color: #fff;
  transition: background .25s ease;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 22px 20px 18px;
}
.brand-mark {
  width: 42px; height: 42px;
  border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, var(--c-gold), var(--c-gold-deep));
  color: #fff;
  box-shadow: 0 6px 16px rgba(184, 153, 90, 0.35);
}
.brand-name { font-size: 21px; font-weight: 700; letter-spacing: 3px; color: var(--c-sidebar-brand); }
.brand-sub { font-size: 11px; color: var(--c-sidebar-sub); letter-spacing: 2px; margin-top: 2px; }

.side-menu { flex: 1; overflow-y: auto; padding: 6px 0; }
.side-menu :deep(.el-menu) { background: transparent; }
.side-menu :deep(.el-menu-item),
.side-menu :deep(.el-sub-menu__title) {
  height: 46px; line-height: 46px;
  margin: 2px 10px; border-radius: 10px;
  color: var(--c-sidebar-text);
}
.side-menu :deep(.el-menu-item:hover),
.side-menu :deep(.el-sub-menu__title:hover) {
  background: var(--c-sidebar-hover); color: #fff;
}
.side-menu :deep(.el-menu-item.is-active) {
  background: var(--c-sidebar-active-bg);
  color: var(--c-sidebar-active-text); font-weight: 600;
  box-shadow: inset 3px 0 0 var(--c-gold);
}
.side-menu :deep(.el-sub-menu .el-menu-item) {
  min-width: 0; padding-left: 52px !important; height: 42px; line-height: 42px;
}
.side-menu :deep(.el-sub-menu__icon-arrow) { color: var(--c-sidebar-sub); }

.sidebar-footer { padding: 12px 14px 16px; }
.date-card {
  border: 1px solid var(--c-date-border);
  background: var(--c-date-bg);
  border-radius: 12px;
  padding: 12px 14px;
}
.date-label { font-size: 11px; color: var(--c-sidebar-sub); letter-spacing: 2px; }
.date-value { font-size: 15px; color: var(--c-sidebar-active-text); font-weight: 600; margin: 4px 0 8px; }
.date-status { font-size: 12px; color: var(--c-sidebar-text); display: flex; align-items: center; gap: 7px; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: #5fc98a; box-shadow: 0 0 0 3px rgba(95,201,138,0.18); }

/* 主区 */
.main-area { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.topbar {
  height: 64px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 26px;
  background: var(--c-topbar-bg);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--c-line);
  transition: background .25s ease;
}
.page-heading .page-title { font-size: 19px; }
.breadcrumb { font-size: 12px; color: var(--c-muted); margin-top: 3px; }
.topbar-right { display: flex; align-items: center; gap: 16px; }
.search-box { width: 240px; }
.theme-switch :deep(.el-radio-button__inner) { padding: 7px 12px; }
.bell { cursor: pointer; color: var(--c-primary-deep); display: flex; }
.user-box { display: flex; align-items: center; gap: 10px; cursor: pointer; padding: 4px 6px; border-radius: 10px; }
.user-box:hover { background: var(--c-bg-soft); }
.avatar {
  width: 38px; height: 38px; border-radius: 50%;
  background: linear-gradient(135deg, var(--c-primary-soft), var(--c-primary-deep));
  color: var(--c-sidebar-brand); font-family: var(--font-serif); font-size: 17px;
  display: flex; align-items: center; justify-content: center;
  border: 1px solid var(--c-avatar-border);
}
.user-name { font-size: 14px; font-weight: 600; color: var(--c-ink); line-height: 1.2; }
.user-role { font-size: 11px; color: var(--c-muted); margin-top: 2px; }
.arrow { color: var(--c-muted); }

.content { flex: 1; overflow-y: auto; padding: 22px 26px 28px; }

.fade-enter-active, .fade-leave-active { transition: opacity 0.18s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
