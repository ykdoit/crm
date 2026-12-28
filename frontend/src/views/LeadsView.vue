<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from '../components/Modal.vue'
import CIcon from '../components/CIcon.vue'
import { notify } from '../notify'
import { fmtDateTime, leadStatusMap, statusLabel, statusTone, toDateTimeInput } from '../utils'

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
const filters = reactive({ keyword: '', status: '' })
const showForm = ref(false)
const saving = ref(false)
const formError = ref('')
const form = reactive<Row>({})

function blankForm() {
  return {
    id: 0,
    name: '',
    source: '',
    contact_name: '',
    contact_phone: '',
    product_interest: '',
    status: 'new',
    owner_id: props.meta.owners[0]?.id ?? null,
    next_follow_at: '',
    remark: '',
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.leads({ page: page.value, page_size: pageSize, ...filters })
    items.value = res.items
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  load()
}

function goPage(next: number) {
  const pages = Math.max(1, Math.ceil(total.value / pageSize))
  if (next < 1 || next > pages) return
  page.value = next
  load()
}

function openCreate() {
  Object.assign(form, blankForm())
  formError.value = ''
  showForm.value = true
}

function openEdit(row: Row) {
  Object.assign(form, {
    id: row.id,
    name: row.name || '',
    source: row.source || '',
    contact_name: row.contact_name || '',
    contact_phone: row.contact_phone || '',
    product_interest: row.product_interest || '',
    status: row.status || 'new',
    owner_id: row.owner_id ?? null,
    next_follow_at: toDateTimeInput(row.next_follow_at),
    remark: row.remark || '',
  })
  formError.value = ''
  showForm.value = true
}

async function save() {
  formError.value = ''
  if (!String(form.name || '').trim()) {
    formError.value = '请填写线索名称'
    return
  }
  saving.value = true
  try {
    const payload = {
      name: String(form.name).trim(),
      source: form.source || '',
      contact_name: form.contact_name || '',
      contact_phone: form.contact_phone || '',
      product_interest: form.product_interest || '',
      status: form.status || 'new',
      owner_id: form.owner_id ? Number(form.owner_id) : null,
      next_follow_at: form.next_follow_at ? form.next_follow_at : null,
      remark: form.remark || '',
    }
    if (form.id) await api.updateLead(form.id, payload)
    else await api.createLead(payload)
    notify(form.id ? '线索已更新' : '线索已创建')
    showForm.value = false
    await load()
  } catch (e) {
    formError.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}

async function convert(row: Row) {
  if (!window.confirm(`确认将线索「${row.name}」转为客户？`)) return
  try {
    await api.convertLead(row.id)
    notify('线索已转为客户')
    await load()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

async function remove(row: Row) {
  if (!window.confirm(`确认删除线索「${row.name}」？`)) return
  try {
    await api.deleteLead(row.id)
    notify('线索已删除')
    await load()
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
        <h1 class="page-title">线索管理</h1>
        <p class="page-desc">登记、分配和跟进销售线索，支持线索转客户。</p>
      </div>
      <div class="page-actions">
        <button v-if="can('lead:write')" type="button" class="btn btn-primary" @click="openCreate"><CIcon name="plus" :size="14" />新增线索</button>
      </div>
    </div>

    <div class="toolbar">
      <input v-model="filters.keyword" class="input" placeholder="搜索线索名称 / 联系人 / 电话" @keyup.enter="search" />
      <select v-model="filters.status" class="select" aria-label="线索状态">
        <option value="">全部状态</option>
        <option v-for="item in meta.lead_statuses" :key="item.value" :value="item.value">{{ item.label }}</option>
      </select>
      <button type="button" class="btn btn-primary" @click="search">查询</button>
      <button type="button" class="btn" @click="filters.keyword = ''; filters.status = ''; search()">重置</button>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <section class="card">
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>线索</th><th>来源</th><th>联系人</th><th>意向产品</th><th>状态</th><th>负责人</th><th>下次跟进</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in items" :key="row.id">
              <td>
                <span class="cell-main">{{ row.name }}</span>
                <span class="cell-sub">{{ row.code }}</span>
              </td>
              <td>{{ row.source || '-' }}</td>
              <td>
                <span class="cell-main" style="font-weight: 400">{{ row.contact_name || '-' }}</span>
                <span class="cell-sub">{{ row.contact_phone || '-' }}</span>
              </td>
              <td>{{ row.product_interest || '-' }}</td>
              <td><span class="badge" :class="statusTone(leadStatusMap, row.status)">{{ statusLabel(leadStatusMap, row.status) }}</span></td>
              <td>{{ row.owner_name || '-' }}</td>
              <td>{{ fmtDateTime(row.next_follow_at) }}</td>
              <td>
                <div class="actions">
                  <button v-if="can('lead:write')" type="button" class="link-btn" @click="openEdit(row)">编辑</button>
                  <button v-if="can('lead:write') && row.status !== 'converted'" type="button" class="link-btn" @click="convert(row)">转客户</button>
                  <button v-if="can('lead:write')" type="button" class="link-btn danger" @click="remove(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!loading && !items.length"><td colspan="8" class="empty">暂无线索数据</td></tr>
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

    <Modal :open="showForm" :title="form.id ? '编辑线索' : '新增线索'" @close="showForm = false">
      <div v-if="formError" class="alert" style="margin-bottom: 12px">{{ formError }}</div>
      <div class="form-grid">
        <div class="field span-2">
          <label>线索名称 <span class="req">*</span></label>
          <input v-model.trim="form.name" class="input" placeholder="如：某某公司 CRM 咨询" maxlength="128" />
        </div>
        <div class="field">
          <label>线索来源</label>
          <select v-model="form.source" class="select">
            <option value="">请选择</option>
            <option v-for="item in meta.dicts.lead_source || []" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="form.status" class="select">
            <option v-for="item in meta.lead_statuses" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field"><label>联系人</label><input v-model.trim="form.contact_name" class="input" placeholder="联系人姓名" /></div>
        <div class="field"><label>联系电话</label><input v-model.trim="form.contact_phone" class="input" placeholder="手机号或座机" /></div>
        <div class="field"><label>意向产品</label><input v-model.trim="form.product_interest" class="input" placeholder="如：CRM 标准版" /></div>
        <div class="field">
          <label>负责人</label>
          <select v-model="form.owner_id" class="select">
            <option :value="null">当前账号</option>
            <option v-for="owner in meta.owners" :key="owner.id" :value="owner.id">{{ owner.name }}（{{ owner.username }}）</option>
          </select>
        </div>
        <div class="field"><label>下次跟进时间</label><input v-model="form.next_follow_at" class="input" type="datetime-local" /></div>
        <div class="field span-2"><label>备注</label><textarea v-model="form.remark" class="textarea" rows="3" placeholder="线索背景和沟通要点" /></div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showForm = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </div>
</template>
