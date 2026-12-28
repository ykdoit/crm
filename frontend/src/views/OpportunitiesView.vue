<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from '../components/Modal.vue'
import CIcon from '../components/CIcon.vue'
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

const viewMode = ref<'table' | 'board'>('table')
const boardItems = ref<Row[]>([])
const boardLoading = ref(false)
const draggingId = ref<number | null>(null)
const dragOverStage = ref('')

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

function search() {
  if (viewMode.value === 'board') loadBoard()
  else { page.value = 1; load() }
}
function goPage(next: number) {
  const pages = Math.max(1, Math.ceil(total.value / pageSize))
  if (next < 1 || next > pages) return
  page.value = next
  load()
}

async function loadBoard() {
  boardLoading.value = true
  error.value = ''
  try {
    const res = await api.opportunities({ page: 1, page_size: 500, keyword: filters.keyword })
    boardItems.value = res.items
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    boardLoading.value = false
  }
}

function switchView(mode: 'table' | 'board') {
  if (viewMode.value === mode) return
  viewMode.value = mode
  if (mode === 'board') loadBoard()
  else load()
}

const boardColumns = computed(() => {
  const stages = props.meta.opportunity_stages.length
    ? props.meta.opportunity_stages
    : [{ label: '初步接触', value: 'initial' }]
  return stages.map((stage) => {
    const rows = boardItems.value
      .filter((row) => row.stage === stage.value)
      .sort((a, b) => Number(b.amount || 0) - Number(a.amount || 0))
    return {
      ...stage,
      items: rows,
      total: rows.reduce((sum, row) => sum + Number(row.amount || 0), 0),
    }
  })
})

const boardSummary = computed(() => {
  const totalCount = boardItems.value.length
  const totalAmount = boardItems.value.reduce((sum, row) => sum + Number(row.amount || 0), 0)
  const openCount = boardItems.value.filter((row) => !['won', 'lost'].includes(row.stage)).length
  return { totalCount, totalAmount, openCount }
})

function onDragStart(row: Row, event: DragEvent) {
  if (!props.can('opportunity:write')) return
  draggingId.value = row.id
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(row.id))
  }
}

function onDragEnd() {
  draggingId.value = null
  dragOverStage.value = ''
}

function onDragOver(stage: string) {
  if (!draggingId.value) return
  dragOverStage.value = stage
}

async function onDrop(stage: string) {
  const id = draggingId.value
  const targetStage = stage
  draggingId.value = null
  dragOverStage.value = ''
  if (!id || !props.can('opportunity:write')) return
  const row = boardItems.value.find((item) => item.id === id)
  if (!row || row.stage === targetStage) return
  try {
    await api.updateOpportunity(id, { stage: targetStage })
    notify(`商机已移动到「${statusLabel(stageMap, targetStage)}」`)
    await Promise.all([loadBoard(), load()])
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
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
    if (viewMode.value === 'board') await loadBoard()
    else await load()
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
    if (viewMode.value === 'board') await loadBoard()
    else await load()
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
        <div class="view-switch" role="group" aria-label="视图切换">
          <button type="button" :class="{ active: viewMode === 'table' }" @click="switchView('table')">列表</button>
          <button type="button" :class="{ active: viewMode === 'board' }" @click="switchView('board')">销售看板</button>
        </div>
        <button v-if="can('opportunity:write')" type="button" class="btn btn-primary" @click="openCreate"><CIcon name="plus" :size="14" />新增商机</button>
      </div>
    </div>

    <div class="toolbar">
      <input v-model="filters.keyword" class="input" placeholder="搜索商机名称 / 编号" @keyup.enter="search" />
      <select v-if="viewMode === 'table'" v-model="filters.stage" class="select" aria-label="商机阶段">
        <option value="">全部阶段</option>
        <option v-for="item in meta.opportunity_stages" :key="item.value" :value="item.value">{{ item.label }}</option>
      </select>
      <button type="button" class="btn btn-primary" @click="search">查询</button>
      <button type="button" class="btn" @click="filters.keyword = ''; filters.stage = ''; search()">重置</button>
      <span v-if="viewMode === 'board'" class="small muted" style="margin-left: 4px">拖拽商机卡片可推进销售阶段</span>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <template v-if="viewMode === 'board'">
      <div class="board-summary">
        <div class="board-summary__item"><span>商机总数</span><strong>{{ boardSummary.totalCount }}</strong></div>
        <div class="board-summary__item"><span>在跟商机</span><strong>{{ boardSummary.openCount }}</strong></div>
        <div class="board-summary__item"><span>商机总金额</span><strong>{{ fmtMoney(boardSummary.totalAmount) }}</strong></div>
      </div>
      <div v-if="boardLoading && !boardItems.length" class="card card-pad loading-line">正在加载商机看板…</div>
      <div v-else class="kanban-board">
        <section
          v-for="col in boardColumns"
          :key="col.value"
          class="kanban-col"
          :class="{ 'is-drag-over': dragOverStage === col.value }"
          @dragover.prevent="onDragOver(col.value)"
          @dragleave="dragOverStage = ''"
          @drop.prevent="onDrop(col.value)"
        >
          <header class="kanban-col__head">
            <div class="flex">
              <span class="kanban-dot" :class="`is-${col.value}`" />
              <strong>{{ col.label }}</strong>
            </div>
            <span class="kanban-count">{{ col.items.length }}</span>
          </header>
          <div class="kanban-col__amount">{{ fmtMoney(col.total) }}</div>
          <div class="kanban-col__body">
            <div
              v-for="row in col.items"
              :key="row.id"
              class="kanban-card"
              :class="{ 'is-dragging': draggingId === row.id }"
              :draggable="can('opportunity:write')"
              @dragstart="onDragStart(row, $event)"
              @dragend="onDragEnd"
              @click="openEdit(row)"
            >
              <div class="kanban-card__top">
                <strong>{{ row.name }}</strong>
                <span class="kanban-card__amount">{{ fmtMoney(row.amount) }}</span>
              </div>
              <div class="cell-sub">{{ row.customer_name || '-' }}</div>
              <div class="kanban-card__meta">
                <span>{{ row.owner_name || '-' }}</span>
                <span>{{ fmtDate(row.expected_close_date) }}</span>
              </div>
            </div>
            <div v-if="!col.items.length" class="kanban-empty">暂无商机</div>
          </div>
        </section>
      </div>
    </template>

    <section v-else class="card">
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
          <input v-model.trim="form.name" class="input" placeholder="如：某某公司 CRM 项目" maxlength="160" />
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

<style scoped>
.view-switch {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--panel-2);
}
.view-switch button {
  border: 0;
  padding: 5px 10px;
  border-radius: 7px;
  background: transparent;
  color: var(--text-2);
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.view-switch button.active {
  background: var(--surface);
  color: var(--primary);
  font-weight: 600;
  box-shadow: var(--shadow);
}
.board-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 14px;
}
.board-summary__item {
  padding: 11px 14px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.board-summary__item span { color: var(--text-3); font-size: 12px; }
.board-summary__item strong { font-size: 17px; font-variant-numeric: tabular-nums; }
.kanban-board {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(230px, 1fr);
  gap: 12px;
  overflow-x: auto;
  padding-bottom: 6px;
  align-items: start;
}
.kanban-col {
  min-height: 240px;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel-2);
  transition: border-color 0.15s, background 0.15s, box-shadow 0.15s;
}
.kanban-col.is-drag-over {
  border-color: var(--primary);
  background: var(--primary-soft);
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.08);
}
.kanban-col__head { display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--text); font-size: 13px; }
.kanban-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-3); }
.kanban-dot.is-initial { background: #94a3b8; }
.kanban-dot.is-requirement { background: #3b82f6; }
.kanban-dot.is-proposal { background: #6366f1; }
.kanban-dot.is-negotiation { background: #f59e0b; }
.kanban-dot.is-won { background: #16a34a; }
.kanban-dot.is-lost { background: #ef4444; }
.kanban-count {
  min-width: 22px; height: 22px; padding: 0 6px; border-radius: 999px;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--panel); color: var(--text-2); font-size: 11px; font-weight: 600;
}
.kanban-col__amount { margin: 6px 0 10px; color: var(--text-3); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.kanban-col__body { display: grid; gap: 8px; }
.kanban-card {
  padding: 10px 11px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel);
  box-shadow: var(--shadow);
  cursor: pointer;
  display: grid;
  gap: 5px;
  transition: border-color 0.15s, transform 0.15s, box-shadow 0.15s;
}
.kanban-card:hover { border-color: #b6c6e3; transform: translateY(-1px); box-shadow: 0 6px 16px rgba(20, 40, 80, 0.08); }
.kanban-card.is-dragging { opacity: 0.45; }
.kanban-card__top { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.kanban-card__top strong { font-size: 12.5px; line-height: 1.4; color: var(--text); }
.kanban-card__amount { color: var(--primary); font-size: 12px; font-weight: 650; white-space: nowrap; }
.kanban-card__meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--text-3); font-size: 11px; }
.kanban-empty { padding: 18px 8px; text-align: center; color: var(--text-3); font-size: 12px; }
@media (max-width: 760px) {
  .board-summary { grid-template-columns: 1fr; }
}
</style>
