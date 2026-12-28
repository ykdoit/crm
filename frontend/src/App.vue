<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, getToken, setToken, type MetaData, type UserInfo } from './api'
import { notices } from './notify'
import ThemeSwitcher from './components/ThemeSwitcher.vue'
import LoginView from './views/LoginView.vue'
import DashboardView from './views/DashboardView.vue'
import LeadsView from './views/LeadsView.vue'
import CustomersView from './views/CustomersView.vue'
import FollowUpsView from './views/FollowUpsView.vue'
import OpportunitiesView from './views/OpportunitiesView.vue'
import ContractsView from './views/ContractsView.vue'
import ReportsView from './views/ReportsView.vue'
import SystemView from './views/SystemView.vue'

interface NavItem {
  key: string
  label: string
  icon: string
  perms: string[]
}

const navItems: NavItem[] = [
  { key: 'dashboard', label: '工作台', icon: '📊', perms: ['report:read'] },
  { key: 'leads', label: '线索管理', icon: '🎯', perms: ['lead:read'] },
  { key: 'customers', label: '客户管理', icon: '🏢', perms: ['customer:read'] },
  { key: 'followups', label: '销售跟进', icon: '📝', perms: ['followup:read'] },
  { key: 'opportunities', label: '商机管理', icon: '💼', perms: ['opportunity:read'] },
  { key: 'contracts', label: '合同与回款', icon: '📄', perms: ['contract:read'] },
  { key: 'reports', label: '统计报表', icon: '📈', perms: ['report:read'] },
  { key: 'system', label: '系统管理', icon: '⚙️', perms: ['system:user', 'system:role', 'system:dict', 'system:log'] },
]

const emptyMeta: MetaData = {
  owners: [],
  dicts: {},
  lead_statuses: [],
  opportunity_stages: [],
  contract_statuses: [],
  customer_levels: [],
}

const user = ref<UserInfo | null>(null)
const meta = ref<MetaData>({ ...emptyMeta })
const booting = ref(!!getToken())
const active = ref('dashboard')
const metaLoading = ref(false)

function can(permission: string): boolean {
  const perms = user.value?.permissions || []
  return perms.includes('*') || perms.includes(permission)
}

const visibleNav = computed(() => navItems.filter((item) => item.perms.some((perm) => can(perm))))
const activeItem = computed(() => visibleNav.value.find((item) => item.key === active.value) || visibleNav.value[0])
const scopeLabel = computed(() => (user.value?.data_scope === 'all' ? '全部数据' : '本人数据'))
const roleLabel = computed(() => user.value?.role_name || user.value?.role_code || '')
const initial = computed(() => (user.value?.name || user.value?.username || 'U').slice(0, 1).toUpperCase())

async function loadMeta() {
  metaLoading.value = true
  try {
    meta.value = await api.meta()
  } catch {
    // 元数据加载失败不阻塞主要功能
  } finally {
    metaLoading.value = false
  }
}

async function loadMe() {
  try {
    user.value = await api.me()
    await loadMeta()
    if (!visibleNav.value.some((item) => item.key === active.value)) {
      active.value = visibleNav.value[0]?.key || 'dashboard'
    }
  } catch {
    setToken('')
    user.value = null
  } finally {
    booting.value = false
  }
}

function onLoggedIn(info: UserInfo) {
  user.value = info
  active.value = 'dashboard'
  loadMeta()
}

async function logout() {
  try {
    await api.logout()
  } catch {
    // ignore
  }
  setToken('')
  user.value = null
  meta.value = { ...emptyMeta }
  active.value = 'dashboard'
}

function onAuthExpired() {
  user.value = null
  meta.value = { ...emptyMeta }
}

onMounted(() => {
  window.addEventListener('crm-auth-expired', onAuthExpired)
  if (getToken()) loadMe()
  else booting.value = false
})
onBeforeUnmount(() => window.removeEventListener('crm-auth-expired', onAuthExpired))
</script>

<template>
  <div v-if="booting" class="loading-line" style="padding-top: 30vh">正在加载系统…</div>
  <LoginView v-else-if="!user" @logged-in="onLoggedIn" />
  <div v-else class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-logo">CRM</span>
        <div>
          <div class="brand-name">客户关系管理</div>
          <div class="brand-sub">销售与客户运营</div>
        </div>
      </div>
      <nav class="nav">
        <button
          v-for="item in visibleNav"
          :key="item.key"
          type="button"
          class="nav-item"
          :class="{ active: active === item.key }"
          @click="active = item.key"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span>{{ item.label }}</span>
        </button>
      </nav>
      <div class="sidebar-foot">
        <div class="side-user">
          <span class="side-avatar">{{ initial }}</span>
          <div>
            <div class="side-user-name">{{ user.name || user.username }}</div>
            <div class="side-user-role">{{ roleLabel }} · {{ scopeLabel }}</div>
          </div>
        </div>
        <button type="button" class="side-logout" @click="logout">退出登录</button>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <div>
          <div class="topbar-title">{{ activeItem?.label || '工作台' }}</div>
          <div class="topbar-sub">当前账号：{{ user.name || user.username }}（{{ user.username }}） · {{ roleLabel }}</div>
        </div>
        <div class="topbar-right">
          <ThemeSwitcher />
          <span class="badge blue">{{ roleLabel }}</span>
          <span class="badge gray">{{ scopeLabel }}</span>
        </div>
      </header>

      <main class="content">
        <DashboardView v-if="active === 'dashboard'" :meta="meta" @navigate="active = $event" />
        <LeadsView v-else-if="active === 'leads'" :meta="meta" :can="can" />
        <CustomersView v-else-if="active === 'customers'" :meta="meta" :can="can" />
        <FollowUpsView v-else-if="active === 'followups'" :meta="meta" :can="can" />
        <OpportunitiesView v-else-if="active === 'opportunities'" :meta="meta" :can="can" />
        <ContractsView v-else-if="active === 'contracts'" :meta="meta" :can="can" />
        <ReportsView v-else-if="active === 'reports'" :can="can" />
        <SystemView v-else-if="active === 'system'" :user="user" :can="can" @meta-changed="loadMeta" />
        <div v-else class="card card-pad empty">暂无可用模块</div>
      </main>
    </div>

    <div class="toast-stack">
      <div v-for="item in notices" :key="item.id" class="toast" :class="item.type">{{ item.text }}</div>
    </div>
  </div>
</template>
