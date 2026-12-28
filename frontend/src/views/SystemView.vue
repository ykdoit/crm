<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api, type OptionItem, type Row, type UserInfo } from '../api'
import Modal from '../components/Modal.vue'
import CIcon from '../components/CIcon.vue'
import { notify } from '../notify'
import { fmtDateTime, truncate } from '../utils'

const props = defineProps<{
  user: UserInfo
  can: (perm: string) => boolean
}>()
const emit = defineEmits<{ (e: 'meta-changed'): void }>()

const allTabs = [
  { key: 'users', label: '用户管理', perm: 'system:user' },
  { key: 'roles', label: '角色权限', perm: 'system:role' },
  { key: 'dicts', label: '数据字典', perm: 'system:dict' },
  { key: 'logs', label: '操作日志', perm: 'system:log' },
]
const tabs = computed(() => allTabs.filter((item) => props.can(item.perm)))
const active = ref('')

// 用户
const users = ref<Row[]>([])
const userTotal = ref(0)
const userPage = ref(1)
const userPageSize = 10
const userFilters = reactive({ keyword: '', status: '' })
const roles = ref<Row[]>([])
const showUserModal = ref(false)
const userSaving = ref(false)
const userError = ref('')
const userForm = reactive<Row>({})
const usersLoading = ref(false)

// 角色
const permissions = ref<{ code: string; name: string }[]>([])
const rolesLoading = ref(false)
const showRoleModal = ref(false)
const roleSaving = ref(false)
const roleError = ref('')
const roleForm = reactive<Row>({ permissions: [] as string[] })

// 字典
const dicts = ref<Row[]>([])
const dictCategories = ref<string[]>([])
const dictFilter = ref('')
const dictsLoading = ref(false)
const showDictModal = ref(false)
const dictSaving = ref(false)
const dictError = ref('')
const dictForm = reactive<Row>({})

// 日志
const logs = ref<Row[]>([])
const logTotal = ref(0)
const logPage = ref(1)
const logPageSize = 15
const logFilters = reactive({ module: '', username: '', keyword: '' })
const logsLoading = ref(false)

const error = ref('')

async function loadUsers() {
  usersLoading.value = true
  error.value = ''
  try {
    const res = await api.users({ page: userPage.value, page_size: userPageSize, ...userFilters })
    users.value = res.items
    userTotal.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    usersLoading.value = false
  }
}

async function loadRoles() {
  rolesLoading.value = true
  error.value = ''
  try {
    const [roleRes, permRes] = await Promise.all([api.roles(), api.permissions()])
    roles.value = roleRes.items
    permissions.value = permRes.items
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    rolesLoading.value = false
  }
}

async function loadDicts() {
  dictsLoading.value = true
  error.value = ''
  try {
    const res = await api.dicts({ category: dictFilter.value })
    dicts.value = res.items
    dictCategories.value = res.categories || []
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    dictsLoading.value = false
  }
}

async function loadLogs() {
  logsLoading.value = true
  error.value = ''
  try {
    const res = await api.logs({ page: logPage.value, page_size: logPageSize, ...logFilters })
    logs.value = res.items
    logTotal.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    logsLoading.value = false
  }
}

function loadActive() {
  if (active.value === 'users') loadUsers()
  else if (active.value === 'roles') loadRoles()
  else if (active.value === 'dicts') loadDicts()
  else if (active.value === 'logs') loadLogs()
}

function openCreateUser() {
  Object.assign(userForm, { id: 0, username: '', password: '', name: '', phone: '', status: 'active', role_id: roles.value[0]?.id ?? null })
  userError.value = ''
  showUserModal.value = true
}

function openEditUser(row: Row) {
  Object.assign(userForm, { id: row.id, username: row.username || '', password: '', name: row.name || '', phone: row.phone || '', status: row.status || 'active', role_id: row.role_id ?? null })
  userError.value = ''
  showUserModal.value = true
}

async function saveUser() {
  userError.value = ''
  if (!String(userForm.username || '').trim()) { userError.value = '请填写用户名'; return }
  if (!userForm.id && String(userForm.password || '').length < 6) { userError.value = '密码至少 6 位'; return }
  userSaving.value = true
  try {
    const payload: Row = {
      username: String(userForm.username).trim(), name: userForm.name || '', phone: userForm.phone || null,
      status: userForm.status || 'active', role_id: userForm.role_id ? Number(userForm.role_id) : null,
    }
    if (userForm.password) payload.password = userForm.password
    if (userForm.id) await api.updateUser(userForm.id, payload)
    else await api.createUser(payload)
    notify(userForm.id ? '用户已更新' : '用户已创建')
    showUserModal.value = false
    await loadUsers()
    emit('meta-changed')
  } catch (e) {
    userError.value = e instanceof Error ? e.message : String(e)
  } finally {
    userSaving.value = false
  }
}

async function removeUser(row: Row) {
  if (!window.confirm(`确认删除用户「${row.username}」？`)) return
  try {
    await api.deleteUser(row.id)
    notify('用户已删除')
    await loadUsers()
    emit('meta-changed')
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

function openCreateRole() {
  Object.assign(roleForm, { id: 0, code: '', name: '', description: '', data_scope: 'own', permissions: [] as string[] })
  roleError.value = ''
  showRoleModal.value = true
}

function openEditRole(row: Row) {
  Object.assign(roleForm, {
    id: row.id, code: row.code || '', name: row.name || '', description: row.description || '',
    data_scope: row.data_scope || 'own', permissions: [...(row.permissions || [])],
  })
  roleError.value = ''
  showRoleModal.value = true
}

function togglePermission(code: string) {
  const list = roleForm.permissions as string[]
  roleForm.permissions = list.includes(code) ? list.filter((item) => item !== code) : [...list, code]
}

async function saveRole() {
  roleError.value = ''
  if (!roleForm.id && String(roleForm.code || '').trim().length < 2) { roleError.value = '请填写至少 2 位角色编码'; return }
  if (!String(roleForm.name || '').trim()) { roleError.value = '请填写角色名称'; return }
  roleSaving.value = true
  try {
    const payload: Row = {
      name: roleForm.name, description: roleForm.description || '',
      data_scope: roleForm.data_scope || 'own', permissions: roleForm.permissions || [],
    }
    if (roleForm.id) await api.updateRole(roleForm.id, payload)
    else await api.createRole({ code: String(roleForm.code).trim(), ...payload })
    notify(roleForm.id ? '角色已更新' : '角色已创建')
    showRoleModal.value = false
    await loadRoles()
  } catch (e) {
    roleError.value = e instanceof Error ? e.message : String(e)
  } finally {
    roleSaving.value = false
  }
}

async function removeRole(row: Row) {
  if (!window.confirm(`确认删除角色「${row.name}」？`)) return
  try {
    await api.deleteRole(row.id)
    notify('角色已删除')
    await loadRoles()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

function openCreateDict() {
  Object.assign(dictForm, { id: 0, category: dictFilter.value || dictCategories.value[0] || '', label: '', value: '', sort_order: 0, enabled: true })
  dictError.value = ''
  showDictModal.value = true
}

function openEditDict(row: Row) {
  Object.assign(dictForm, { id: row.id, category: row.category || '', label: row.label || '', value: row.value || '', sort_order: row.sort_order ?? 0, enabled: !!row.enabled })
  dictError.value = ''
  showDictModal.value = true
}

async function saveDict() {
  dictError.value = ''
  if (!String(dictForm.category || '').trim() || !String(dictForm.label || '').trim() || !String(dictForm.value || '').trim()) {
    dictError.value = '请填写字典分类、显示名和值'
    return
  }
  dictSaving.value = true
  try {
    const payload = {
      category: String(dictForm.category).trim(), label: String(dictForm.label).trim(), value: String(dictForm.value).trim(),
      sort_order: Number(dictForm.sort_order) || 0, enabled: !!dictForm.enabled,
    }
    if (dictForm.id) await api.updateDict(dictForm.id, payload)
    else await api.createDict(payload)
    notify(dictForm.id ? '字典项已更新' : '字典项已创建')
    showDictModal.value = false
    await loadDicts()
    emit('meta-changed')
  } catch (e) {
    dictError.value = e instanceof Error ? e.message : String(e)
  } finally {
    dictSaving.value = false
  }
}

async function removeDict(row: Row) {
  if (!window.confirm(`确认删除字典项「${row.label}」？`)) return
  try {
    await api.deleteDict(row.id)
    notify('字典项已删除')
    await loadDicts()
    emit('meta-changed')
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

function searchUsers() { userPage.value = 1; loadUsers() }
function goUserPage(next: number) {
  const pages = Math.max(1, Math.ceil(userTotal.value / userPageSize))
  if (next < 1 || next > pages) return
  userPage.value = next
  loadUsers()
}
function searchLogs() { logPage.value = 1; loadLogs() }
function goLogPage(next: number) {
  const pages = Math.max(1, Math.ceil(logTotal.value / logPageSize))
  if (next < 1 || next > pages) return
  logPage.value = next
  loadLogs()
}

watch(active, () => { loadActive() })
watch(dictFilter, () => { if (active.value === 'dicts') loadDicts() })

onMounted(() => {
  active.value = tabs.value[0]?.key || ''
  if (active.value) loadActive()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1 class="page-title">系统管理</h1>
        <p class="page-desc">维护后台用户、角色权限、数据字典，并查看操作日志。</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn" @click="loadActive">刷新</button>
      </div>
    </div>

    <div class="tabs">
      <button v-for="tab in tabs" :key="tab.key" type="button" :class="{ active: active === tab.key }" @click="active = tab.key">{{ tab.label }}</button>
    </div>
    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <template v-if="active === 'users'">
      <div class="toolbar">
        <input v-model="userFilters.keyword" class="input" placeholder="搜索用户名 / 姓名 / 手机号" @keyup.enter="searchUsers" />
        <select v-model="userFilters.status" class="select" aria-label="用户状态">
          <option value="">全部状态</option><option value="active">正常</option><option value="disabled">停用</option>
        </select>
        <button type="button" class="btn btn-primary" @click="searchUsers">查询</button>
        <div class="toolbar-right">
          <button v-if="can('system:user')" type="button" class="btn btn-primary" @click="openCreateUser"><CIcon name="plus" :size="14" />新增用户</button>
        </div>
      </div>
      <section class="card">
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>ID</th><th>用户名</th><th>姓名</th><th>手机号</th><th>角色</th><th>数据范围</th><th>状态</th><th>最近登录</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="row in users" :key="row.id">
                <td>{{ row.id }}</td>
                <td><span class="cell-main">{{ row.username }}</span></td>
                <td>{{ row.name || '-' }}</td>
                <td>{{ row.phone || '-' }}</td>
                <td><span class="badge blue">{{ row.role_name || '-' }}</span></td>
                <td>{{ row.data_scope === 'all' ? '全部数据' : '本人数据' }}</td>
                <td><span class="badge" :class="row.status === 'active' ? 'green' : 'gray'">{{ row.status === 'active' ? '正常' : '停用' }}</span></td>
                <td>{{ fmtDateTime(row.last_login_at) }}</td>
                <td>
                  <div class="actions">
                    <button v-if="can('system:user')" type="button" class="link-btn" @click="openEditUser(row)">编辑</button>
                    <button v-if="can('system:user') && row.id !== user.id" type="button" class="link-btn danger" @click="removeUser(row)">删除</button>
                  </div>
                </td>
              </tr>
              <tr v-if="!usersLoading && !users.length"><td colspan="9" class="empty">暂无用户</td></tr>
              <tr v-if="usersLoading"><td colspan="9" class="empty">加载中…</td></tr>
            </tbody>
          </table>
        </div>
        <div class="pagination">
          <span>共 {{ userTotal }} 条 · 第 {{ userPage }} / {{ Math.max(1, Math.ceil(userTotal / userPageSize)) }} 页</span>
          <div class="pagination-actions">
            <button type="button" class="btn btn-sm" :disabled="userPage <= 1" @click="goUserPage(userPage - 1)">上一页</button>
            <button type="button" class="btn btn-sm" :disabled="userPage >= Math.max(1, Math.ceil(userTotal / userPageSize))" @click="goUserPage(userPage + 1)">下一页</button>
          </div>
        </div>
      </section>
    </template>

    <template v-else-if="active === 'roles'">
      <div class="toolbar">
        <span class="small muted">角色用于控制菜单与操作权限，数据范围控制可见客户数据。</span>
        <div class="toolbar-right">
          <button v-if="can('system:role')" type="button" class="btn btn-primary" @click="openCreateRole"><CIcon name="plus" :size="14" />新增角色</button>
        </div>
      </div>
      <section class="card">
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>ID</th><th>角色编码</th><th>角色名称</th><th>数据范围</th><th>权限数</th><th>用户数</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="row in roles" :key="row.id">
                <td>{{ row.id }}</td>
                <td><span class="cell-main">{{ row.code }}</span></td>
                <td><span class="cell-main">{{ row.name }}</span><span class="cell-sub">{{ row.description }}</span></td>
                <td><span class="badge" :class="row.data_scope === 'all' ? 'indigo' : 'gray'">{{ row.data_scope === 'all' ? '全部数据' : '本人数据' }}</span></td>
                <td>{{ (row.permissions || []).includes('*') ? '全部' : (row.permissions || []).length }}</td>
                <td>{{ row.user_count ?? 0 }}</td>
                <td>
                  <div class="actions">
                    <button v-if="can('system:role')" type="button" class="link-btn" @click="openEditRole(row)">编辑</button>
                    <button v-if="can('system:role') && !row.is_system" type="button" class="link-btn danger" @click="removeRole(row)">删除</button>
                  </div>
                </td>
              </tr>
              <tr v-if="!rolesLoading && !roles.length"><td colspan="7" class="empty">暂无角色</td></tr>
              <tr v-if="rolesLoading"><td colspan="7" class="empty">加载中…</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <template v-else-if="active === 'dicts'">
      <div class="toolbar">
        <select v-model="dictFilter" class="select" aria-label="字典分类">
          <option value="">全部分类</option>
          <option v-for="cat in dictCategories" :key="cat" :value="cat">{{ cat }}</option>
        </select>
        <button type="button" class="btn" @click="loadDicts">查询</button>
        <div class="toolbar-right">
          <button v-if="can('system:dict')" type="button" class="btn btn-primary" @click="openCreateDict"><CIcon name="plus" :size="14" />新增字典项</button>
        </div>
      </div>
      <section class="card">
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>分类</th><th>显示名称</th><th>值</th><th class="num">排序</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="row in dicts" :key="row.id">
                <td><span class="badge gray">{{ row.category }}</span></td>
                <td><span class="cell-main" style="font-weight: 500">{{ row.label }}</span></td>
                <td>{{ row.value }}</td>
                <td class="num">{{ row.sort_order }}</td>
                <td><span class="badge" :class="row.enabled ? 'green' : 'gray'">{{ row.enabled ? '启用' : '停用' }}</span></td>
                <td>
                  <div class="actions">
                    <button v-if="can('system:dict')" type="button" class="link-btn" @click="openEditDict(row)">编辑</button>
                    <button v-if="can('system:dict')" type="button" class="link-btn danger" @click="removeDict(row)">删除</button>
                  </div>
                </td>
              </tr>
              <tr v-if="!dictsLoading && !dicts.length"><td colspan="6" class="empty">暂无字典项</td></tr>
              <tr v-if="dictsLoading"><td colspan="6" class="empty">加载中…</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <template v-else-if="active === 'logs'">
      <div class="toolbar">
        <input v-model="logFilters.module" class="input" placeholder="模块，如 lead / system" @keyup.enter="searchLogs" />
        <input v-model="logFilters.username" class="input" placeholder="操作人账号" @keyup.enter="searchLogs" />
        <input v-model="logFilters.keyword" class="input" placeholder="动作或对象关键词" @keyup.enter="searchLogs" />
        <button type="button" class="btn btn-primary" @click="searchLogs">查询</button>
      </div>
      <section class="card">
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>时间</th><th>操作人</th><th>模块 / 动作</th><th>对象</th><th>详情</th><th>IP</th></tr></thead>
            <tbody>
              <tr v-for="row in logs" :key="row.id">
                <td>{{ fmtDateTime(row.created_at) }}</td>
                <td>{{ row.username || '-' }}</td>
                <td><span class="badge blue">{{ row.module }}</span> <span class="small">{{ row.action }}</span></td>
                <td>{{ row.target_type }}<template v-if="row.target_id"> #{{ row.target_id }}</template></td>
                <td><span class="small" :title="JSON.stringify(row.detail)">{{ truncate(JSON.stringify(row.detail || {}), 32) }}</span></td>
                <td class="small">{{ row.ip || '-' }}</td>
              </tr>
              <tr v-if="!logsLoading && !logs.length"><td colspan="6" class="empty">暂无操作日志</td></tr>
              <tr v-if="logsLoading"><td colspan="6" class="empty">加载中…</td></tr>
            </tbody>
          </table>
        </div>
        <div class="pagination">
          <span>共 {{ logTotal }} 条 · 第 {{ logPage }} / {{ Math.max(1, Math.ceil(logTotal / logPageSize)) }} 页</span>
          <div class="pagination-actions">
            <button type="button" class="btn btn-sm" :disabled="logPage <= 1" @click="goLogPage(logPage - 1)">上一页</button>
            <button type="button" class="btn btn-sm" :disabled="logPage >= Math.max(1, Math.ceil(logTotal / logPageSize))" @click="goLogPage(logPage + 1)">下一页</button>
          </div>
        </div>
      </section>
    </template>

    <div v-if="!tabs.length" class="card card-pad empty">当前账号无权访问系统管理模块</div>

    <Modal :open="showUserModal" :title="userForm.id ? '编辑用户' : '新增用户'" @close="showUserModal = false">
      <div v-if="userError" class="alert" style="margin-bottom: 12px">{{ userError }}</div>
      <div class="form-grid">
        <div class="field"><label>用户名 <span class="req">*</span></label><input v-model.trim="userForm.username" class="input" :disabled="!!userForm.id" placeholder="登录账号" /></div>
        <div class="field"><label>密码 <span v-if="!userForm.id" class="req">*</span></label><input v-model="userForm.password" class="input" type="password" :placeholder="userForm.id ? '留空表示不修改' : '至少 6 位'" autocomplete="new-password" /></div>
        <div class="field"><label>姓名</label><input v-model.trim="userForm.name" class="input" placeholder="显示名称" /></div>
        <div class="field"><label>手机号</label><input v-model.trim="userForm.phone" class="input" placeholder="选填" /></div>
        <div class="field">
          <label>角色</label>
          <select v-model="userForm.role_id" class="select">
            <option :value="null">未分配</option>
            <option v-for="role in roles" :key="role.id" :value="role.id">{{ role.name }}（{{ role.code }}）</option>
          </select>
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="userForm.status" class="select">
            <option value="active">正常</option><option value="disabled">停用</option>
          </select>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showUserModal = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="userSaving" @click="saveUser">{{ userSaving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>

    <Modal :open="showRoleModal" :title="roleForm.id ? '编辑角色' : '新增角色'" width="720px" @close="showRoleModal = false">
      <div v-if="roleError" class="alert" style="margin-bottom: 12px">{{ roleError }}</div>
      <div class="form-grid">
        <div class="field"><label>角色编码 <span v-if="!roleForm.id" class="req">*</span></label><input v-model.trim="roleForm.code" class="input" :disabled="!!roleForm.id" placeholder="如 sales_assistant" /></div>
        <div class="field"><label>角色名称 <span class="req">*</span></label><input v-model.trim="roleForm.name" class="input" placeholder="如 销售助理" /></div>
        <div class="field"><label>数据范围</label><select v-model="roleForm.data_scope" class="select"><option value="own">本人数据</option><option value="all">全部数据</option></select></div>
        <div class="field"><label>描述</label><input v-model.trim="roleForm.description" class="input" placeholder="角色职责说明" /></div>
        <div class="field span-2">
          <label>功能权限</label>
          <div class="perm-grid">
            <label v-for="item in permissions" :key="item.code" class="check-row">
              <input type="checkbox" :checked="(roleForm.permissions || []).includes(item.code)" @change="togglePermission(item.code)" />
              <span>{{ item.name }} <span class="muted">（{{ item.code }}）</span></span>
            </label>
          </div>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showRoleModal = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="roleSaving" @click="saveRole">{{ roleSaving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>

    <Modal :open="showDictModal" :title="dictForm.id ? '编辑字典项' : '新增字典项'" @close="showDictModal = false">
      <div v-if="dictError" class="alert" style="margin-bottom: 12px">{{ dictError }}</div>
      <div class="form-grid">
        <div class="field"><label>字典分类 <span class="req">*</span></label><input v-model.trim="dictForm.category" class="input" placeholder="如 customer_industry" /></div>
        <div class="field"><label>显示名称 <span class="req">*</span></label><input v-model.trim="dictForm.label" class="input" placeholder="如 制造业" /></div>
        <div class="field"><label>值 <span class="req">*</span></label><input v-model.trim="dictForm.value" class="input" placeholder="如 manufacturing" /></div>
        <div class="field"><label>排序</label><input v-model.number="dictForm.sort_order" class="input" type="number" /></div>
        <label class="check-row span-2"><input v-model="dictForm.enabled" type="checkbox" /> 启用该字典项</label>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showDictModal = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="dictSaving" @click="saveDict">{{ dictSaving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </div>
</template>
