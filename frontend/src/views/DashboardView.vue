<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import { fmtDate, fmtDateTime, fmtMoney, fmtMoneyCompact, leadStatusMap, statusLabel, stageMap, paymentStatusMap, truncate } from '../utils'

defineProps<{ meta: MetaData }>()
const emit = defineEmits<{ (e: 'navigate', key: string): void }>()

const loading = ref(true)
const error = ref('')
const summary = ref<Row | null>(null)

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

const kpis = computed(() => {
  const s = summary.value || {}
  return [
    { label: '客户总数', value: s.customer_total ?? 0, hint: `本月新增 ${s.customer_new_this_month ?? 0} 家`, tone: 'blue' },
    { label: '线索总数', value: s.lead_total ?? 0, hint: `待跟进 ${s.lead_open ?? 0} 条 · 已转化 ${s.lead_converted ?? 0} 条`, tone: 'indigo' },
    { label: '商机金额', value: fmtMoneyCompact(s.opportunity_amount), hint: `${s.opportunity_total ?? 0} 个商机 · 赢单 ${s.opportunity_won_count ?? 0} 个`, tone: 'amber' },
    { label: '合同金额', value: fmtMoneyCompact(s.contract_amount), hint: `${s.contract_total ?? 0} 份合同`, tone: 'green' },
    { label: '已回款', value: fmtMoneyCompact(s.received_amount), hint: `未回款 ${fmtMoneyCompact(s.unreceived_amount)}`, tone: 'green' },
    { label: '待回款/逾期', value: `${s.pending_payment_count ?? 0} / ${s.overdue_payment_count ?? 0}`, hint: '待回款 / 逾期笔数', tone: (s.overdue_payment_count ?? 0) > 0 ? 'red' : 'blue' },
  ]
})

const leadRows = computed(() => {
  const rows = (summary.value?.lead_by_status || []) as Row[]
  const max = Math.max(1, ...rows.map((r) => Number(r.count || 0)))
  return rows.map((r) => ({
    label: statusLabel(leadStatusMap, r.key),
    count: Number(r.count || 0),
    width: `${Math.max(6, Math.round((Number(r.count || 0) / max) * 100))}%`,
  }))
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

const recentFollowUps = computed(() => (summary.value?.recent_followups || []) as Row[])
const recentPayments = computed(() => (summary.value?.recent_payments || []) as Row[])

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1 class="page-title">工作台</h1>
        <p class="page-desc">查看客户、线索、商机与合同回款的整体经营情况。</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn" :disabled="loading" @click="load">刷新</button>
        <button type="button" class="btn btn-primary" @click="emit('navigate', 'leads')">新增线索</button>
      </div>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 14px">{{ error }}</div>
    <div v-if="loading && !summary" class="card card-pad loading-line">正在加载看板数据…</div>

    <template v-else-if="summary">
      <div class="kpi-grid">
        <div v-for="card in kpis" :key="card.label" class="kpi-card" :class="card.tone">
          <div class="kpi-label">{{ card.label }}</div>
          <div class="kpi-value">{{ card.value }}</div>
          <div class="kpi-hint">{{ card.hint }}</div>
        </div>
      </div>

      <div class="grid-2" style="margin-bottom: 16px">
        <section class="card">
          <header class="card-head">
            <div>
              <h2 class="card-title">线索状态分布</h2>
              <p class="card-desc">按当前线索状态统计</p>
            </div>
            <button type="button" class="link-btn" @click="emit('navigate', 'leads')">查看线索 →</button>
          </header>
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
          <header class="card-head">
            <div>
              <h2 class="card-title">商机阶段分布</h2>
              <p class="card-desc">按预计金额汇总各销售阶段</p>
            </div>
            <button type="button" class="link-btn" @click="emit('navigate', 'opportunities')">查看商机 →</button>
          </header>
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

      <div class="grid-2">
        <section class="card">
          <header class="card-head">
            <div>
              <h2 class="card-title">最近跟进</h2>
              <p class="card-desc">最新的销售跟进记录</p>
            </div>
            <button type="button" class="link-btn" @click="emit('navigate', 'followups')">查看全部 →</button>
          </header>
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>对象</th><th>跟进方式</th><th>内容</th><th>负责人</th><th>时间</th></tr></thead>
              <tbody>
                <tr v-for="row in recentFollowUps" :key="row.id">
                  <td>
                    <span class="cell-main">{{ row.customer_name || row.lead_name || row.opportunity_name || '-' }}</span>
                    <span v-if="row.opportunity_name && row.customer_name" class="cell-sub">{{ row.opportunity_name }}</span>
                  </td>
                  <td>{{ row.method === 'phone' ? '电话' : row.method === 'wechat' ? '微信' : row.method === 'visit' ? '上门拜访' : row.method === 'email' ? '邮件' : row.method }}</td>
                  <td><span class="cell-main" style="font-weight: 400">{{ truncate(row.content, 24) }}</span></td>
                  <td>{{ row.owner_name || '-' }}</td>
                  <td>{{ fmtDateTime(row.created_at) }}</td>
                </tr>
                <tr v-if="!recentFollowUps.length"><td colspan="5" class="empty">暂无跟进记录</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="card">
          <header class="card-head">
            <div>
              <h2 class="card-title">回款计划与记录</h2>
              <p class="card-desc">近期回款计划及状态</p>
            </div>
            <button type="button" class="link-btn" @click="emit('navigate', 'contracts')">查看合同 →</button>
          </header>
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>合同</th><th class="num">金额</th><th>到期日</th><th>状态</th></tr></thead>
              <tbody>
                <tr v-for="row in recentPayments" :key="row.id">
                  <td>
                    <span class="cell-main">{{ row.contract_no }}</span>
                    <span class="cell-sub">{{ row.customer_name }}</span>
                  </td>
                  <td class="num">{{ fmtMoney(row.amount) }}</td>
                  <td>{{ fmtDate(row.due_date) }}</td>
                  <td><span class="badge" :class="statusLabel(paymentStatusMap, row.status) ? (paymentStatusMap[row.status]?.tone || 'gray') : 'gray'">{{ statusLabel(paymentStatusMap, row.status) }}</span></td>
                </tr>
                <tr v-if="!recentPayments.length"><td colspan="4" class="empty">暂无回款记录</td></tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>
