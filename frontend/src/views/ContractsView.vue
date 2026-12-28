<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from '../components/Modal.vue'
import CIcon from '../components/CIcon.vue'
import { notify } from '../notify'
import { contractStatusMap, fmtDate, fmtMoney, paymentStatusMap, statusLabel, statusTone } from '../utils'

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
const customers = ref<Row[]>([])

const showForm = ref(false)
const saving = ref(false)
const formError = ref('')
const form = reactive<Row>({})

const showPayments = ref(false)
const paymentContract = ref<Row | null>(null)
const payments = ref<Row[]>([])
const paymentLoading = ref(false)
const paymentError = ref('')
const paymentSaving = ref(false)
const paymentForm = reactive<Row>({})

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
    const res = await api.contracts({ page: page.value, page_size: pageSize, ...filters })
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
    id: 0, contract_no: '', name: '', customer_id: customers.value[0]?.id ?? null, amount: 0,
    sign_date: '', start_date: '', end_date: '', status: 'draft',
    owner_id: props.meta.owners[0]?.id ?? null, remark: '',
  })
  formError.value = ''
  showForm.value = true
}

function openEdit(row: Row) {
  Object.assign(form, {
    id: row.id, contract_no: row.contract_no || '', name: row.name || '', customer_id: row.customer_id ?? null,
    amount: row.amount || 0, sign_date: row.sign_date || '', start_date: row.start_date || '',
    end_date: row.end_date || '', status: row.status || 'draft', owner_id: row.owner_id ?? null,
    remark: row.remark || '',
  })
  formError.value = ''
  showForm.value = true
}

async function save() {
  formError.value = ''
  if (!form.customer_id) { formError.value = '请选择客户'; return }
  if (!String(form.contract_no || '').trim() && !form.id) {
    // 后端自动生成合同编号
  }
  saving.value = true
  try {
    const payload = {
      contract_no: String(form.contract_no || '').trim(),
      name: form.name || '',
      customer_id: Number(form.customer_id),
      amount: Number(form.amount) || 0,
      sign_date: form.sign_date || null,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
      status: form.status || 'draft',
      owner_id: form.owner_id ? Number(form.owner_id) : null,
      remark: form.remark || '',
    }
    if (form.id) await api.updateContract(form.id, payload)
    else await api.createContract(payload)
    notify(form.id ? '合同已更新' : '合同已创建')
    showForm.value = false
    await load()
  } catch (e) {
    formError.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}

async function remove(row: Row) {
  if (!window.confirm(`确认删除合同「${row.contract_no}」及其回款记录？`)) return
  try {
    await api.deleteContract(row.id)
    notify('合同已删除')
    await load()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

function blankPayment() {
  return { id: 0, amount: 0, due_date: '', paid_date: '', method: 'bank', remark: '' }
}

async function loadPayments() {
  if (!paymentContract.value) return
  paymentLoading.value = true
  paymentError.value = ''
  try {
    const res = await api.payments({ page: 1, page_size: 200, contract_id: paymentContract.value.id })
    payments.value = res.items
  } catch (e) {
    paymentError.value = e instanceof Error ? e.message : String(e)
  } finally {
    paymentLoading.value = false
  }
}

function openPayments(row: Row) {
  paymentContract.value = row
  payments.value = []
  Object.assign(paymentForm, blankPayment())
  paymentError.value = ''
  showPayments.value = true
  loadPayments()
}

function editPayment(row: Row) {
  Object.assign(paymentForm, {
    id: row.id, amount: row.amount || 0, due_date: row.due_date || '', paid_date: row.paid_date || '',
    method: row.method || 'bank', remark: row.remark || '',
  })
  paymentError.value = ''
}

function resetPaymentForm() {
  Object.assign(paymentForm, blankPayment())
  paymentError.value = ''
}

async function savePayment() {
  if (!paymentContract.value) return
  paymentError.value = ''
  if (!(Number(paymentForm.amount) > 0)) { paymentError.value = '请输入正确的回款金额'; return }
  paymentSaving.value = true
  try {
    const payload = {
      contract_id: paymentContract.value.id,
      amount: Number(paymentForm.amount),
      due_date: paymentForm.due_date || null,
      paid_date: paymentForm.paid_date || null,
      method: paymentForm.method || '',
      remark: paymentForm.remark || '',
    }
    if (paymentForm.id) await api.updatePayment(paymentForm.id, payload)
    else await api.createPayment(payload)
    notify(paymentForm.id ? '回款记录已更新' : '回款计划已添加')
    Object.assign(paymentForm, blankPayment())
    await Promise.all([loadPayments(), load()])
  } catch (e) {
    paymentError.value = e instanceof Error ? e.message : String(e)
  } finally {
    paymentSaving.value = false
  }
}

async function markPaid(row: Row) {
  if (!window.confirm(`确认登记该笔回款 ${fmtMoney(row.amount)} 已到账？`)) return
  try {
    const today = new Date().toISOString().slice(0, 10)
    await api.updatePayment(row.id, { paid_date: row.paid_date || today })
    notify('已登记回款')
    await Promise.all([loadPayments(), load()])
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

async function removePayment(row: Row) {
  if (!window.confirm('确认删除该回款记录？')) return
  try {
    await api.deletePayment(row.id)
    notify('回款记录已删除')
    await Promise.all([loadPayments(), load()])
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
        <h1 class="page-title">合同与回款</h1>
        <p class="page-desc">维护合同台账、回款计划和回款登记，跟踪合同执行与回款进度。</p>
      </div>
      <div class="page-actions">
        <button v-if="can('contract:write')" type="button" class="btn btn-primary" @click="openCreate"><CIcon name="plus" :size="14" />新增合同</button>
      </div>
    </div>

    <div class="toolbar">
      <input v-model="filters.keyword" class="input" placeholder="搜索合同编号 / 名称" @keyup.enter="search" />
      <select v-model="filters.status" class="select" aria-label="合同状态">
        <option value="">全部状态</option>
        <option v-for="item in meta.contract_statuses" :key="item.value" :value="item.value">{{ item.label }}</option>
      </select>
      <button type="button" class="btn btn-primary" @click="search">查询</button>
      <button type="button" class="btn" @click="filters.keyword = ''; filters.status = ''; search()">重置</button>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <section class="card">
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr><th>合同</th><th>客户</th><th class="num">合同金额</th><th class="num">已回款</th><th class="num">未回款</th><th>状态</th><th>签订日期</th><th>负责人</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in items" :key="row.id">
              <td>
                <span class="cell-main">{{ row.contract_no }}</span>
                <span class="cell-sub">{{ row.name || '-' }}</span>
              </td>
              <td>{{ row.customer_name || '-' }}</td>
              <td class="num">{{ fmtMoney(row.amount) }}</td>
              <td class="num" style="color: var(--green)">{{ fmtMoney(row.paid_amount) }}</td>
              <td class="num" :style="{ color: row.unpaid_amount > 0 ? 'var(--amber)' : 'var(--text-3)' }">{{ fmtMoney(row.unpaid_amount) }}</td>
              <td><span class="badge" :class="statusTone(contractStatusMap, row.status)">{{ statusLabel(contractStatusMap, row.status) }}</span></td>
              <td>{{ fmtDate(row.sign_date) }}</td>
              <td>{{ row.owner_name || '-' }}</td>
              <td>
                <div class="actions">
                  <button type="button" class="link-btn" @click="openPayments(row)">回款管理</button>
                  <button v-if="can('contract:write')" type="button" class="link-btn" @click="openEdit(row)">编辑</button>
                  <button v-if="can('contract:write')" type="button" class="link-btn danger" @click="remove(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!loading && !items.length"><td colspan="9" class="empty">暂无合同数据</td></tr>
            <tr v-if="loading"><td colspan="9" class="empty">加载中…</td></tr>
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

    <Modal :open="showForm" :title="form.id ? '编辑合同' : '新增合同'" @close="showForm = false">
      <div v-if="formError" class="alert" style="margin-bottom: 12px">{{ formError }}</div>
      <div class="form-grid">
        <div class="field"><label>合同编号</label><input v-model.trim="form.contract_no" class="input" placeholder="留空自动生成，如 HT20260001" /></div>
        <div class="field"><label>合同名称</label><input v-model.trim="form.name" class="input" placeholder="如：CRM 开发合同" /></div>
        <div class="field">
          <label>关联客户 <span class="req">*</span></label>
          <select v-model="form.customer_id" class="select">
            <option :value="null">请选择客户</option>
            <option v-for="customer in customers" :key="customer.id" :value="customer.id">{{ customer.name }}</option>
          </select>
        </div>
        <div class="field"><label>合同金额（元）</label><input v-model.number="form.amount" class="input" type="number" min="0" step="1000" /></div>
        <div class="field"><label>签订日期</label><input v-model="form.sign_date" class="input" type="date" /></div>
        <div class="field">
          <label>合同状态</label>
          <select v-model="form.status" class="select">
            <option v-for="item in meta.contract_statuses" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
        </div>
        <div class="field"><label>开始日期</label><input v-model="form.start_date" class="input" type="date" /></div>
        <div class="field"><label>结束日期</label><input v-model="form.end_date" class="input" type="date" /></div>
        <div class="field">
          <label>负责人</label>
          <select v-model="form.owner_id" class="select">
            <option :value="null">当前账号</option>
            <option v-for="owner in meta.owners" :key="owner.id" :value="owner.id">{{ owner.name }}（{{ owner.username }}）</option>
          </select>
        </div>
        <div class="field span-2"><label>备注</label><textarea v-model="form.remark" class="textarea" rows="3" placeholder="付款约定、交付要求等" /></div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showForm = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>

    <Modal :open="showPayments" :title="`回款管理 · ${paymentContract?.contract_no || ''}`" width="800px" @close="showPayments = false">
      <div v-if="paymentContract" class="card card-pad" style="margin-bottom: 14px; background: var(--panel-2)">
        <div class="flex flex-wrap" style="gap: 22px">
          <div><div class="small muted">合同名称</div><strong>{{ paymentContract.name || '-' }}</strong></div>
          <div><div class="small muted">客户</div><strong>{{ paymentContract.customer_name }}</strong></div>
          <div><div class="small muted">合同金额</div><strong>{{ fmtMoney(paymentContract.amount) }}</strong></div>
          <div><div class="small muted">已回款</div><strong style="color: var(--green)">{{ fmtMoney(paymentContract.paid_amount) }}</strong></div>
          <div><div class="small muted">未回款</div><strong style="color: var(--amber)">{{ fmtMoney(paymentContract.unpaid_amount) }}</strong></div>
        </div>
      </div>
      <div v-if="paymentError" class="alert" style="margin-bottom: 12px">{{ paymentError }}</div>
      <div class="table-wrap" style="border: 1px solid var(--border); border-radius: 9px; margin-bottom: 14px">
        <table class="table">
          <thead><tr><th class="num">金额</th><th>到期日</th><th>回款日期</th><th>方式</th><th>状态</th><th>备注</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="row in payments" :key="row.id">
              <td class="num">{{ fmtMoney(row.amount) }}</td>
              <td>{{ fmtDate(row.due_date) }}</td>
              <td>{{ fmtDate(row.paid_date) }}</td>
              <td>{{ meta.dicts.payment_method?.find((i) => i.value === row.method)?.label || row.method || '-' }}</td>
              <td><span class="badge" :class="statusTone(paymentStatusMap, row.status)">{{ statusLabel(paymentStatusMap, row.status) }}</span></td>
              <td>{{ row.remark || '-' }}</td>
              <td>
                <div class="actions">
                  <button v-if="!row.paid_date && can('payment:write')" type="button" class="link-btn" @click="markPaid(row)">登记回款</button>
                  <button v-if="can('payment:write')" type="button" class="link-btn" @click="editPayment(row)">编辑</button>
                  <button v-if="can('payment:write')" type="button" class="link-btn danger" @click="removePayment(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!paymentLoading && !payments.length"><td colspan="7" class="empty">暂无回款记录</td></tr>
            <tr v-if="paymentLoading"><td colspan="7" class="empty">加载中…</td></tr>
          </tbody>
        </table>
      </div>

      <div v-if="can('payment:write')" class="card card-pad" style="background: var(--panel-2)">
        <div class="flex" style="justify-content: space-between; margin-bottom: 10px">
          <strong style="font-size: 13px">{{ paymentForm.id ? '编辑回款记录' : '新增回款计划 / 回款记录' }}</strong>
          <button v-if="paymentForm.id" type="button" class="link-btn muted" @click="resetPaymentForm">取消编辑</button>
        </div>
        <div class="form-grid">
          <div class="field"><label>金额（元）<span class="req">*</span></label><input v-model.number="paymentForm.amount" class="input" type="number" min="0" step="100" /></div>
          <div class="field"><label>到期日</label><input v-model="paymentForm.due_date" class="input" type="date" /></div>
          <div class="field"><label>回款日期</label><input v-model="paymentForm.paid_date" class="input" type="date" /><span class="field-hint">填写回款日期表示已到账；留空表示计划中</span></div>
          <div class="field">
            <label>回款方式</label>
            <select v-model="paymentForm.method" class="select">
              <option value="">请选择</option>
              <option v-for="item in meta.dicts.payment_method || []" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select>
          </div>
          <div class="field span-2"><label>备注</label><input v-model.trim="paymentForm.remark" class="input" placeholder="如：首付款 / 验收尾款" /></div>
        </div>
        <div class="form-actions" style="margin-top: 12px">
          <button type="button" class="btn btn-primary" :disabled="paymentSaving" @click="savePayment">{{ paymentSaving ? '保存中…' : paymentForm.id ? '保存回款记录' : '添加回款记录' }}</button>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showPayments = false">关闭</button>
      </template>
    </Modal>
  </div>
</template>
