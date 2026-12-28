<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from '../components/Modal.vue'
import CIcon from '../components/CIcon.vue'
import CustomerDetailDrawer from '../components/CustomerDetailDrawer.vue'
import { notify } from '../notify'
import { customerLevelMap, fmtDateTime, statusLabel, statusTone } from '../utils'

const props = defineProps<{
  meta: MetaData
  can: (perm: string) => boolean
}>()

const loading = ref(false)
const error = ref('')
const items = ref<Row[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const filters = reactive({ keyword: '', industry: '', level: '' })

const showForm = ref(false)
const saving = ref(false)
const formError = ref('')
const duplicateMatches = ref<Row[]>([])
const form = reactive<Row>({})

const showTransfer = ref(false)
const transferTarget = ref<Row | null>(null)
const transferOwnerId = ref<number | null>(null)
const transferring = ref(false)

const showContacts = ref(false)
const contactCustomer = ref<Row | null>(null)
const contacts = ref<Row[]>([])
const contactLoading = ref(false)
const contactForm = reactive<Row>({})
const contactSaving = ref(false)
const contactError = ref('')

const showDetail = ref(false)
const detailId = ref<number | null>(null)

function blankForm() {
  return {
    id: 0, name: '', industry: '', scale: '', region: '', level: 'normal', source: '',
    tags: '', owner_id: props.meta.owners[0]?.id ?? null, status: 'active', remark: '',
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.customers({ page: page.value, page_size: pageSize, ...filters })
    items.value = res.items
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function search() { page.value = 1; load() }
function goPage(next: number) {
  const pages = Math.max(1, Math.ceil(total.value / pageSize))
  if (next < 1 || next > pages) return
  page.value = next
  load()
}

function openCreate() {
  Object.assign(form, blankForm())
  formError.value = ''
  duplicateMatches.value = []
  showForm.value = true
}

function openEdit(row: Row) {
  Object.assign(form, {
    id: row.id, name: row.name || '', industry: row.industry || '', scale: row.scale || '',
    region: row.region || '', level: row.level || 'normal', source: row.source || '',
    tags: (row.tags || []).join('，'), owner_id: row.owner_id ?? null,
    status: row.status || 'active', remark: row.remark || '',
  })
  formError.value = ''
  duplicateMatches.value = []
  showForm.value = true
}

async function checkDuplicate() {
  const name = String(form.name || '').trim()
  if (form.id || name.length < 2) { duplicateMatches.value = []; return }
  try {
    const res = await api.checkDuplicateCustomer(name)
    duplicateMatches.value = res.items || []
  } catch {
    duplicateMatches.value = []
  }
}

async function save() {
  formError.value = ''
  if (!String(form.name || '').trim()) { formError.value = '请填写客户名称'; return }
  saving.value = true
  try {
    const payload = {
      name: String(form.name).trim(),
      industry: form.industry || '',
      scale: form.scale || '',
      region: form.region || '',
      level: form.level || 'normal',
      source: form.source || '',
      tags: String(form.tags || '').split(/[,，]+/).map((v) => v.trim()).filter(Boolean),
      owner_id: form.owner_id ? Number(form.owner_id) : null,
      status: form.status || 'active',
      remark: form.remark || '',
    }
    if (form.id) await api.updateCustomer(form.id, payload)
    else await api.createCustomer(payload)
    notify(form.id ? '客户已更新' : '客户已创建')
    showForm.value = false
    await load()
  } catch (e) {
    formError.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}

async function remove(row: Row) {
  if (!window.confirm(`确认删除客户「${row.name}」？`)) return
  try {
    await api.deleteCustomer(row.id)
    notify('客户已删除')
    await load()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

function openTransfer(row: Row) {
  transferTarget.value = row
  transferOwnerId.value = row.owner_id ?? props.meta.owners[0]?.id ?? null
  showTransfer.value = true
}

async function saveTransfer() {
  if (!transferTarget.value || !transferOwnerId.value) return
  transferring.value = true
  try {
    await api.transferCustomer(transferTarget.value.id, Number(transferOwnerId.value))
    notify('客户归属已转移')
    showTransfer.value = false
    await load()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    transferring.value = false
  }
}

function blankContact() {
  return { id: 0, name: '', position: '', phone: '', email: '', wechat: '', is_primary: false, remark: '' }
}

async function loadContacts() {
  if (!contactCustomer.value) return
  contactLoading.value = true
  try {
    const res = await api.contacts(contactCustomer.value.id)
    contacts.value = res.items || []
  } catch (e) {
    contactError.value = e instanceof Error ? e.message : String(e)
  } finally {
    contactLoading.value = false
  }
}

function openContacts(row: Row) {
  contactCustomer.value = row
  contacts.value = []
  contactError.value = ''
  Object.assign(contactForm, blankContact())
  showContacts.value = true
  loadContacts()
}

function openDetail(row: Row) {
  detailId.value = row.id
  showDetail.value = true
}

function onDetailEdit(customer: Row) {
  showDetail.value = false
  openEdit(customer)
}

function onDetailContacts(customer: Row) {
  showDetail.value = false
  openContacts(customer)
}

function editContact(row: Row) {
  Object.assign(contactForm, {
    id: row.id, name: row.name || '', position: row.position || '', phone: row.phone || '',
    email: row.email || '', wechat: row.wechat || '', is_primary: !!row.is_primary, remark: row.remark || '',
  })
  contactError.value = ''
}

function resetContactForm() {
  Object.assign(contactForm, blankContact())
  contactError.value = ''
}

async function saveContact() {
  if (!contactCustomer.value) return
  contactError.value = ''
  if (!String(contactForm.name || '').trim()) { contactError.value = '请填写联系人姓名'; return }
  contactSaving.value = true
  try {
    const payload = {
      name: String(contactForm.name).trim(),
      position: contactForm.position || '',
      phone: contactForm.phone || '',
      email: contactForm.email || '',
      wechat: contactForm.wechat || '',
      is_primary: !!contactForm.is_primary,
      remark: contactForm.remark || '',
    }
    if (contactForm.id) await api.updateContact(contactForm.id, payload)
    else await api.createContact(contactCustomer.value.id, payload)
    notify(contactForm.id ? '联系人已更新' : '联系人已添加')
    Object.assign(contactForm, blankContact())
    await Promise.all([loadContacts(), load()])
  } catch (e) {
    contactError.value = e instanceof Error ? e.message : String(e)
  } finally {
    contactSaving.value = false
  }
}

async function removeContact(row: Row) {
  if (!window.confirm(`确认删除联系人「${row.name}」？`)) return
  try {
    await api.deleteContact(row.id)
    notify('联系人已删除')
    await Promise.all([loadContacts(), load()])
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1 class="page-title">客户管理</h1>
        <p class="page-desc">维护客户档案、分级标签、联系人和客户归属。</p>
      </div>
      <div class="page-actions">
        <button v-if="can('customer:write')" type="button" class="btn btn-primary" @click="openCreate"><CIcon name="plus" :size="14" />新增客户</button>
      </div>
    </div>

    <div class="toolbar">
      <input v-model="filters.keyword" class="input" placeholder="搜索客户名称 / 编号 / 地区" @keyup.enter="search" />
      <select v-model="filters.industry" class="select" aria-label="所属行业">
        <option value="">全部行业</option>
        <option v-for="item in meta.dicts.customer_industry || []" :key="item.value" :value="item.value">{{ item.label }}</option>
      </select>
      <select v-model="filters.level" class="select" aria-label="客户等级">
        <option value="">全部等级</option>
        <option v-for="item in meta.customer_levels" :key="item.value" :value="item.value">{{ item.label }}</option>
      </select>
      <button type="button" class="btn btn-primary" @click="search">查询</button>
      <button type="button" class="btn" @click="filters.keyword = ''; filters.industry = ''; filters.level = ''; search()">重置</button>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <section class="card">
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr><th>客户</th><th>行业 / 规模</th><th>地区</th><th>等级</th><th>标签</th><th class="num">联系人</th><th>负责人</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in items" :key="row.id">
              <td>
                <button type="button" class="customer-name-link" @click="openDetail(row)">{{ row.name }}</button>
                <span class="cell-sub">{{ row.code }}</span>
              </td>
              <td>
                <span class="cell-main" style="font-weight: 400">{{ meta.dicts.customer_industry?.find((i) => i.value === row.industry)?.label || row.industry || '-' }}</span>
                <span class="cell-sub">{{ meta.dicts.customer_scale?.find((i) => i.value === row.scale)?.label || row.scale || '-' }}</span>
              </td>
              <td>{{ row.region || '-' }}</td>
              <td><span class="badge" :class="statusTone(customerLevelMap, row.level)">{{ statusLabel(customerLevelMap, row.level) }}</span></td>
              <td><span v-for="tag in row.tags || []" :key="tag" class="tag">{{ tag }}</span><span v-if="!(row.tags || []).length" class="muted">-</span></td>
              <td class="num">{{ row.contact_count ?? 0 }}</td>
              <td>{{ row.owner_name || '-' }}</td>
              <td>
                <div class="actions">
                  <button type="button" class="link-btn" @click="openDetail(row)">详情</button>
                  <button type="button" class="link-btn" @click="openContacts(row)">联系人</button>
                  <button v-if="can('customer:write')" type="button" class="link-btn" @click="openEdit(row)">编辑</button>
                  <button v-if="can('customer:write')" type="button" class="link-btn muted" @click="openTransfer(row)">转移</button>
                  <button v-if="can('customer:write')" type="button" class="link-btn danger" @click="remove(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!loading && !items.length"><td colspan="8" class="empty">暂无客户数据</td></tr>
            <tr v-if="loading"><td colspan="8" class="empty">加载中…</td></tr>
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>共 {{ total }} 条 · 第 {{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }} 页</span>
        <div class="pagination-actions">
          <button type="button" class="btn btn-sm" :disabled="page <= 1" @click="goPage(page - 1)">上一页</button>
          <button type="button" class="btn btn-sm" :disabled="page >= Math.max(1, Math.ceil(total / pageSize))" @click="goPage(page + 1)">下一页</button>
        </div>
      </div>
    </section>

    <Modal :open="showForm" :title="form.id ? '编辑客户' : '新增客户'" @close="showForm = false">
      <div v-if="formError" class="alert" style="margin-bottom: 12px">{{ formError }}</div>
      <div v-if="duplicateMatches.length" class="alert warn" style="margin-bottom: 12px">
        发现相似客户：{{ duplicateMatches.map((item) => item.name).join('、') }}，请确认是否重复。
      </div>
      <div class="form-grid">
        <div class="field span-2">
          <label>客户名称 <span class="req">*</span></label>
          <input v-model.trim="form.name" class="input" placeholder="请输入客户全称" maxlength="128" @blur="checkDuplicate" />
        </div>
        <div class="field">
          <label>所属行业</label>
          <select v-model="form.industry" class="select">
            <option value="">请选择</option>
            <option v-for="item in meta.dicts.customer_industry || []" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>企业规模</label>
          <select v-model="form.scale" class="select">
            <option value="">请选择</option>
            <option v-for="item in meta.dicts.customer_scale || []" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field"><label>所在地区</label><input v-model.trim="form.region" class="input" placeholder="省 / 市" /></div>
        <div class="field">
          <label>客户等级</label>
          <select v-model="form.level" class="select">
            <option v-for="item in meta.customer_levels" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>客户来源</label>
          <select v-model="form.source" class="select">
            <option value="">请选择</option>
            <option v-for="item in meta.dicts.lead_source || []" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>负责人</label>
          <select v-model="form.owner_id" class="select">
            <option :value="null">当前账号</option>
            <option v-for="owner in meta.owners" :key="owner.id" :value="owner.id">{{ owner.name }}（{{ owner.username }}）</option>
          </select>
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="form.status" class="select">
            <option value="active">正常</option>
            <option value="inactive">停用</option>
          </select>
        </div>
        <div class="field"><label>标签</label><input v-model="form.tags" class="input" placeholder="多个标签用逗号分隔" /></div>
        <div class="field span-2"><label>备注</label><textarea v-model="form.remark" class="textarea" rows="3" placeholder="客户背景、需求与注意事项" /></div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showForm = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>

    <Modal :open="showTransfer" title="转移客户归属" width="440px" @close="showTransfer = false">
      <div class="field">
        <label>客户</label>
        <div class="cell-main">{{ transferTarget?.name }}</div>
        <span class="field-hint">当前负责人：{{ transferTarget?.owner_name || '-' }}</span>
      </div>
      <div class="field" style="margin-top: 12px">
        <label>转移给 <span class="req">*</span></label>
        <select v-model="transferOwnerId" class="select">
          <option v-for="owner in meta.owners" :key="owner.id" :value="owner.id">{{ owner.name }}（{{ owner.username }}）</option>
        </select>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showTransfer = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="transferring" @click="saveTransfer">{{ transferring ? '转移中…' : '确认转移' }}</button>
      </template>
    </Modal>

    <Modal :open="showContacts" :title="`联系人 · ${contactCustomer?.name || ''}`" width="760px" @close="showContacts = false">
      <div v-if="contactError" class="alert" style="margin-bottom: 12px">{{ contactError }}</div>
      <div class="table-wrap" style="border: 1px solid var(--border); border-radius: 9px; margin-bottom: 14px">
        <table class="table">
          <thead><tr><th>姓名</th><th>职务</th><th>电话</th><th>邮箱 / 微信</th><th>主联系人</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="row in contacts" :key="row.id">
              <td><span class="cell-main">{{ row.name }}</span></td>
              <td>{{ row.position || '-' }}</td>
              <td>{{ row.phone || '-' }}</td>
              <td>
                <span class="cell-main" style="font-weight: 400">{{ row.email || '-' }}</span>
                <span class="cell-sub">{{ row.wechat || '' }}</span>
              </td>
              <td><span v-if="row.is_primary" class="badge blue">主联系人</span><span v-else class="muted">-</span></td>
              <td>
                <div class="actions">
                  <button v-if="can('customer:write')" type="button" class="link-btn" @click="editContact(row)">编辑</button>
                  <button v-if="can('customer:write')" type="button" class="link-btn danger" @click="removeContact(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!contactLoading && !contacts.length"><td colspan="6" class="empty">暂无联系人</td></tr>
            <tr v-if="contactLoading"><td colspan="6" class="empty">加载中…</td></tr>
          </tbody>
        </table>
      </div>

      <div v-if="can('customer:write')" class="card card-pad" style="background: var(--panel-2)">
        <div class="flex" style="justify-content: space-between; margin-bottom: 10px">
          <strong style="font-size: 13px">{{ contactForm.id ? '编辑联系人' : '新增联系人' }}</strong>
          <button v-if="contactForm.id" type="button" class="link-btn muted" @click="resetContactForm">取消编辑</button>
        </div>
        <div class="form-grid">
          <div class="field"><label>姓名 <span class="req">*</span></label><input v-model.trim="contactForm.name" class="input" placeholder="联系人姓名" /></div>
          <div class="field"><label>职务</label><input v-model.trim="contactForm.position" class="input" placeholder="如：采购经理" /></div>
          <div class="field"><label>电话</label><input v-model.trim="contactForm.phone" class="input" placeholder="手机号或座机" /></div>
          <div class="field"><label>邮箱</label><input v-model.trim="contactForm.email" class="input" placeholder="name@example.com" /></div>
          <div class="field"><label>微信</label><input v-model.trim="contactForm.wechat" class="input" placeholder="微信号" /></div>
          <div class="field"><label>备注</label><input v-model.trim="contactForm.remark" class="input" placeholder="备注信息" /></div>
          <label class="check-row span-2"><input v-model="contactForm.is_primary" type="checkbox" /> 设为主联系人</label>
        </div>
        <div class="form-actions" style="margin-top: 12px">
          <button type="button" class="btn btn-primary" :disabled="contactSaving" @click="saveContact">{{ contactSaving ? '保存中…' : contactForm.id ? '保存联系人' : '添加联系人' }}</button>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showContacts = false">关闭</button>
      </template>
    </Modal>

    <CustomerDetailDrawer
      v-model="showDetail"
      :customer-id="detailId"
      :meta="meta"
      :can="can"
      @edit="onDetailEdit"
      @manage-contacts="onDetailContacts"
      @changed="load"
    />
  </div>
</template>

<style scoped>
.customer-name-link {
  border: 0; background: transparent; padding: 0; margin: 0;
  color: var(--primary); font: inherit; font-weight: 600; cursor: pointer; text-align: left;
}
.customer-name-link:hover { text-decoration: underline; }
</style>
