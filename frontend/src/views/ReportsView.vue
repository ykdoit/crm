<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type Row } from '../api'
import { notify } from '../notify'
import { fmtDate, fmtMoney, fmtMoneyCompact, leadStatusMap, stageMap, statusLabel, statusTone } from '../utils'

const props = defineProps<{ can: (perm: string) => boolean }>()

const loading = ref(true)
const error = ref('')
const exporting = ref('')
const summary = ref<Row | null>(null)

const exportTypes = [
  { type: 'customers', label: '客户' },
  { type: 'leads', label: '线索' },
  { type: 'opportunities', label: '商机' },
  { type: 'contracts', label: '合同' },
  { type: 'payments', label: '回款' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    summary.value = await api.reportSummary()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function download(type: string, format: 'csv' | 'xlsx') {
  if (!props.can('report:export')) return
  exporting.value = `${type}-${format}`
  try {
    await api.downloadReport(type, format)
    notify(`${format.toUpperCase()} 报表已导出`)
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    exporting.value = ''
  }
}

const kpis = computed(() => {
  const s = summary.value || {}
  return [
    { label: '客户总数', value: s.customer_total ?? 0, hint: `本月新增 ${s.customer_new_this_month ?? 0}` },
    { label: '线索总数', value: s.lead_total ?? 0, hint: `待跟进 ${s.lead_open ?? 0} · 已转化 ${s.lead_converted ?? 0}` },
    { label: '商机总额', value: fmtMoneyCompact(s.opportunity_amount), hint: `赢单金额 ${fmtMoneyCompact(s.opportunity_won_amount)}` },
    { label: '合同总额', value: fmtMoneyCompact(s.contract_amount), hint: `${s.contract_total ?? 0} 份合同` },
    { label: '已回款', value: fmtMoneyCompact(s.received_amount), hint: `未回款 ${fmtMoneyCompact(s.unreceived_amount)}` },
    { label: '逾期回款', value: s.overdue_payment_count ?? 0, hint: `待回款 ${s.pending_payment_count ?? 0} 笔` },
  ]
})

const leadRows = computed(() => {
  const rows = (summary.value?.lead_by_status || []) as Row[]
  const max = Math.max(1, ...rows.map((r) => Number(r.count || 0)))
  return rows.map((r) => ({ label: statusLabel(leadStatusMap, r.key), count: Number(r.count || 0), width: `${Math.max(6, Math.round((Number(r.count || 0) / max) * 100))}%` }))
})

const stageRows = computed(() => {
  const rows = (summary.value?.opportunity_by_stage || []) as Row[]
  const max = Math.max(1, ...rows.map((r) => Number(r.amount || 0)))
  return rows.map((r) => ({
    key: r.key,
    label: statusLabel(stageMap, r.key),
    count: Number(r.count || 0),
    amount: Number(r.amount || 0),
    width: r.amount > 0 ? `${Math.max(6, Math.round((Number(r.amount) / max) * 100))}%` : '0%',
  }))
})

const recentPayments = computed(() => (summary.value?.recent_payments || []) as Row[])

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1 class="page-title">统计报表</h1>
        <p class="page-desc">查看经营汇总数据，并导出客户、线索、商机、合同和回款明细。</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn" :disabled="loading" @click="load">刷新</button>
      </div>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 14px">{{ error }}</div>
    <div v-if="loading && !summary" class="card card-pad loading-line">正在加载报表数据…</div>

    <template v-else-if="summary">
      <div class="kpi-grid">
        <div v-for="card in kpis" :key="card.label" class="kpi-card">
          <div class="kpi-label">{{ card.label }}</div>
          <div class="kpi-value">{{ card.value }}</div>
          <div class="kpi-hint">{{ card.hint }}</div>
        </div>
      </div>

      <div class="grid-2" style="margin-bottom: 16px">
        <section class="card">
          <header class="card-head"><div><h2 class="card-title">线索状态</h2><p class="card-desc">按状态统计线索数量</p></div></header>
          <div class="card-body">
            <div v-if="leadRows.length" class="bar-list">
              <div v-for="row in leadRows" :key="row.label" class="bar-row">
                <span class="bar-label">{{ row.label }}</span>
                <div class="bar-track"><span class="bar-fill" :style="{ width: row.width }" /></div>
                <strong class="bar-value">{{ row.count }}</strong>
              </div>
            </div>
            <div v-else class="empty">暂无线索数据</div>
          </div>
        </section>
        <section class="card">
          <header class="card-head"><div><h2 class="card-title">商机阶段金额</h2><p class="card-desc">按销售阶段统计预计金额</p></div></header>
          <div class="card-body">
            <div v-if="stageRows.some((r) => r.count > 0)" class="bar-list">
              <div v-for="row in stageRows" :key="row.key" class="bar-row">
                <span class="bar-label">{{ row.label }}</span>
                <div class="bar-track"><span class="bar-fill" :style="{ width: row.width }" /></div>
                <strong class="bar-value">{{ row.count }} 个 · {{ fmtMoneyCompact(row.amount) }}</strong>
              </div>
            </div>
            <div v-else class="empty">暂无商机数据</div>
          </div>
        </section>
      </div>

      <section class="card" style="margin-bottom: 16px">
        <header class="card-head">
          <div><h2 class="card-title">报表导出</h2><p class="card-desc">支持 CSV 和 XLSX 格式，导出当前账号数据范围内的数据</p></div>
          <span v-if="!can('report:export')" class="badge amber">当前账号无导出权限</span>
        </header>
        <div class="card-body">
          <div class="table-wrap" style="border: 1px solid var(--border); border-radius: 9px">
            <table class="table">
              <thead><tr><th>数据范围</th><th>CSV</th><th>XLSX</th></tr></thead>
              <tbody>
                <tr v-for="item in exportTypes" :key="item.type">
                  <td><span class="cell-main">{{ item.label }}明细</span></td>
                  <td><button type="button" class="btn btn-sm" :disabled="!can('report:export') || !!exporting" @click="download(item.type, 'csv')">{{ exporting === `${item.type}-csv` ? '导出中…' : '导出 CSV' }}</button></td>
                  <td><button type="button" class="btn btn-sm" :disabled="!can('report:export') || !!exporting" @click="download(item.type, 'xlsx')">{{ exporting === `${item.type}-xlsx` ? '导出中…' : '导出 XLSX' }}</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="card">
        <header class="card-head"><div><h2 class="card-title">最近回款记录</h2><p class="card-desc">按到期日排序的回款计划与登记记录</p></div></header>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>合同</th><th>客户</th><th class="num">金额</th><th>到期日</th><th>回款日期</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="row in recentPayments" :key="row.id">
                <td><span class="cell-main">{{ row.contract_no }}</span><span class="cell-sub">{{ row.contract_name }}</span></td>
                <td>{{ row.customer_name }}</td>
                <td class="num">{{ fmtMoney(row.amount) }}</td>
                <td>{{ fmtDate(row.due_date) }}</td>
                <td>{{ fmtDate(row.paid_date) }}</td>
                <td><span class="badge" :class="statusTone({ paid: { tone: 'green' }, pending: { tone: 'amber' }, overdue: { tone: 'red' } }, row.status)">{{ row.status === 'paid' ? '已回款' : row.status === 'overdue' ? '已逾期' : '待回款' }}</span></td>
              </tr>
              <tr v-if="!recentPayments.length"><td colspan="6" class="empty">暂无回款数据</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>
