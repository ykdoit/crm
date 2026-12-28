<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from '../components/Modal.vue'
import { notify } from '../notify'
import { fmtDate, fmtMoney, stageMap, statusLabel, statusTone } from '../utils'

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
const filters = reactive({ keyword: '', stage: '' })
const customers = ref<Row[]>([])

const showForm = ref(false)
const saving = ref(false)
const formError = ref('')
const form = reactive<Row>({})

async function loadCustomers() {
  try {
    const res = await api.customers({ page: 1, page_size: 500 })
    customers.value = res.items
  } catch {
    // ignore
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.opportunities({ page: page.value, page_size: pageSize, ...filters })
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
  Object.assign(form, {
    id: 0, name: '', customer_id: customers.value[0]?.id ?? null, stage: 'initial', amount: 0,
    expected_close_date: '', owner_id: props.meta.owners[0]?.id ?? null, loss_reason: '', remark: '',
  })
  formError.value = ''
  showForm.value = true
}

function openEdit(row: Row) {
  Object.assign(form, {
    id: row.id, name: row.name || '', customer_id: row.customer_id ?? null, stage: row.stage || 'initial',
    amount: row.amount || 0, expected_close_date: row.expected_close_date || '', owner_id: row.owner_id ?? null,
    loss_reason: row.loss_reason || '', remark: row.remark || '',
  })
  formError.value = ''
  showForm.value = true
}

async function save() {
  formError.value = ''
  if (!String(form.name || '').trim()) { formError.value = '请填写商机名称'; return }
  if (!form.customer_id) { formError.value = '请选择客户'; return }
  saving.value = true
  try {
    const payload = {
      name: String(form.name).trim(),
      customer_id: Number(form.customer_id),
      stage: form.stage || 'initial',
      amount: Number(form.amount) || 0,
      expected_close_date: form.expected_close_date || null,
      owner_id: form.owner_id ? Number(form.owner_id) : null,
      loss_reason: form.loss_reason || '',
      remark: form.remark || '',
    }
    if (form.id) await api.updateOpportunity(form.id, payload)
    else await api.createOpportunity(payload)
    notify(form.id ? '商机已更新' : '商机已创建')
    showForm.value = false
    await load()
  } catch (e) {
    formError.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}

async function remove(row: Row) {
  if (!window.confirm(`确认删除商机「${row.name}」？`)) return
  try {
    await api.deleteOpportunity(row.id)
    notify('商机已删除')
    await load()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

onMounted(() => { loadCustomers(); load() })
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1 class="page-title">商机管理</h1>
        <p class="page-desc">登记销售商机、推进销售阶段并记录赢单/输单结果。</p>
      </div>
      <div class="page-actions">
        <button v-if="can('opportunity:write')" type="button" class="btn btn-primary" @click="openCreate">+ 新增商机</button>
      </div>
    </div>

    <div class="toolbar">
      <input v-model="filters.keyword" class="input" placeholder="搜索商机名称 / 编号" @keyup.enter="search" />
      <select v-model="filters.stage" class="select" aria-label="商机阶段">
        <option value="">全部阶段</option>
        <option v-for="item in meta.opportunity_stages" :key="item.value" :value="item.value">{{ item.label }}</option>
      </select>
      <button type="button" class="btn btn-primary" @click="search">查询</button>
      <button type="button" class="btn" @click="filters.keyword = ''; filters.stage = ''; search()">重置</button>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <section class="card">
      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>商机</th><th>客户</th><th>阶段</th><th class="num">预计金额</th><th>预计成交</th><th>负责人</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="row in items" :key="row.id">
              <td>
                <span class="cell-main">{{ row.name }}</span>
                <span class="cell-sub">{{ row.code }}</span>
              </td>
              <td>{{ row.customer_name || '-' }}</td>
              <td><span class="badge" :class="statusTone(stageMap, row.stage)">{{ statusLabel(stageMap, row.stage) }}</span></td>
              <td class="num">{{ fmtMoney(row.amount) }}</td>
              <td>{{ fmtDate(row.expected_close_date) }}</td>
              <td>{{ row.owner_name || '-' }}</td>
              <td>
                <div class="actions">
                  <button v-if="can('opportunity:write')" type="button" class="link-btn" @click="openEdit(row)">编辑</button>
                  <button v-if="can('opportunity:write')" type="button" class="link-btn danger" @click="remove(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!loading && !items.length"><td colspan="7" class="empty">暂无商机数据</td></tr>
            <tr v-if="loading"><td colspan="7" class="empty">加载中…</td></tr>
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

    <Modal :open="showForm" :title="form.id ? '编辑商机' : '新增商机'" @close="showForm = false">
      <div v-if="formError" class="alert" style="margin-bottom: 12px">{{ formError }}</div>
      <div class="form-grid">
        <div class="field span-2">
          <label>商机名称 <span class="req">*</span></label>
          <input v-model.trim="form.name" class="input" placeholder="如：某某公司 CRM 一期项目" maxlength="160" />
        </div>
        <div class="field">
          <label>关联客户 <span class="req">*</span></label>
          <select v-model="form.customer_id" class="select">
            <option :value="null">请选择客户</option>
            <option v-for="customer in customers" :key="customer.id" :value="customer.id">{{ customer.name }}</option>
          </select>
        </div>
        <div class="field">
          <label>销售阶段</label>
          <select v-model="form.stage" class="select">
            <option v-for="item in meta.opportunity_stages" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>预计金额（元）</label>
          <input v-model.number="form.amount" class="input" type="number" min="0" step="1000" />
        </div>
        <div class="field">
          <label>预计成交日期</label>
          <input v-model="form.expected_close_date" class="input" type="date" />
        </div>
        <div class="field">
          <label>负责人</label>
          <select v-model="form.owner_id" class="select">
            <option :value="null">当前账号</option>
            <option v-for="owner in meta.owners" :key="owner.id" :value="owner.id">{{ owner.name }}（{{ owner.username }}）</option>
          </select>
        </div>
        <div v-if="form.stage === 'lost'" class="field">
          <label>输单原因</label>
          <input v-model.trim="form.loss_reason" class="input" placeholder="如：预算不足 / 竞品原因" />
        </div>
        <div class="field span-2">
          <label>备注</label>
          <textarea v-model="form.remark" class="textarea" rows="3" placeholder="商机背景和推进计划" />
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showForm = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </div>
</template>
