<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import CIcon from '../components/CIcon.vue'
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

const todoData = computed(() => (summary.value?.todos || {}) as Row)
const todoFollowups = computed(() => (todoData.value.followups || []) as Row[])
const todoPayments = computed(() => (todoData.value.payments || []) as Row[])
const todoOpportunities = computed(() => (todoData.value.opportunities || []) as Row[])
const todoCounts = computed(() => (todoData.value.counts || {}) as Row)
const todoTotal = computed(() => Number(todoCounts.value.total || 0))

function isOverdue(value?: string | null): boolean {
  return !!value && new Date(value).getTime() < Date.now()
}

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
        <button type="button" class="btn" :disabled="loading" @click="load"><CIcon name="refresh" :size="14" />刷新</button>
        <button type="button" class="btn btn-primary" @click="emit('navigate', 'leads')"><CIcon name="plus" :size="14" />新增线索</button>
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

      <section class="card todo-card">
        <header class="card-head">
          <div>
            <h2 class="card-title">待办提醒</h2>
            <p class="card-desc">优先处理即将到期或已逾期的跟进、回款与商机</p>
          </div>
          <span class="badge" :class="todoTotal > 0 ? 'amber' : 'green'">{{ todoTotal > 0 ? `${todoTotal} 项待处理` : '暂无待办' }}</span>
        </header>
        <div class="todo-columns">
          <div class="todo-col">
            <div class="todo-col__head">
              <span>待跟进 <strong>{{ todoCounts.followups ?? 0 }}</strong></span>
              <button type="button" class="link-btn" @click="emit('navigate', 'followups')">查看全部 →</button>
            </div>
            <button v-for="row in todoFollowups" :key="row.id" type="button" class="todo-row" @click="emit('navigate', 'followups')">
              <span class="grow">
                <strong>{{ row.customer_name || row.lead_name || row.opportunity_name || '跟进对象' }}</strong>
                <small>{{ fmtDateTime(row.next_follow_at) }} · {{ row.owner_name || '-' }}</small>
              </span>
              <span class="badge" :class="isOverdue(row.next_follow_at) ? 'red' : 'amber'">{{ isOverdue(row.next_follow_at) ? '已逾期' : '即将跟进' }}</span>
            </button>
            <div v-if="!todoFollowups.length" class="todo-empty">暂无到期跟进</div>
          </div>

          <div class="todo-col">
            <div class="todo-col__head">
              <span>到期/逾期回款 <strong>{{ todoCounts.payments ?? 0 }}</strong></span>
              <button type="button" class="link-btn" @click="emit('navigate', 'contracts')">查看合同 →</button>
            </div>
            <button v-for="row in todoPayments" :key="row.id" type="button" class="todo-row" @click="emit('navigate', 'contracts')">
              <span class="grow">
                <strong>{{ row.contract_no }} · {{ fmtMoney(row.amount) }}</strong>
                <small>{{ row.customer_name }} · 到期 {{ fmtDate(row.due_date) }}</small>
              </span>
              <span class="badge" :class="row.status === 'overdue' ? 'red' : 'amber'">{{ row.status === 'overdue' ? '已逾期' : '待回款' }}</span>
            </button>
            <div v-if="!todoPayments.length" class="todo-empty">暂无到期回款</div>
          </div>

          <div class="todo-col">
            <div class="todo-col__head">
              <span>临近成交商机 <strong>{{ todoCounts.opportunities ?? 0 }}</strong></span>
              <button type="button" class="link-btn" @click="emit('navigate', 'opportunities')">查看看板 →</button>
            </div>
            <button v-for="row in todoOpportunities" :key="row.id" type="button" class="todo-row" @click="emit('navigate', 'opportunities')">
              <span class="grow">
                <strong>{{ row.name }}</strong>
                <small>{{ row.customer_name }} · {{ fmtMoney(row.amount) }}</small>
              </span>
              <span class="badge" :class="isOverdue(row.expected_close_date) ? 'red' : 'indigo'">{{ fmtDate(row.expected_close_date) }}</span>
            </button>
            <div v-if="!todoOpportunities.length" class="todo-empty">暂无临近成交商机</div>
          </div>
        </div>
      </section>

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

<style scoped>
.todo-card { margin-bottom: 16px; }
.todo-columns {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.todo-col {
  padding: 12px 14px;
  display: grid;
  gap: 8px;
  align-content: start;
  min-width: 0;
  border-right: 1px solid var(--border);
}
.todo-col:last-child { border-right: 0; }
.todo-col__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--text-2);
  font-size: 12px;
  font-weight: 600;
}
.todo-col__head strong { color: var(--text); font-size: 13px; margin-left: 3px; }
.todo-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--panel-2);
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, transform 0.15s;
}
.todo-row:hover { border-color: var(--border-strong); background: var(--panel); transform: translateY(-1px); }
.todo-row strong { display: block; font-size: 12.5px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.todo-row small { display: block; margin-top: 2px; color: var(--text-3); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.todo-empty { padding: 14px 8px; text-align: center; color: var(--text-3); font-size: 12px; border: 1px dashed var(--border); border-radius: 9px; }
@media (max-width: 960px) {
  .todo-columns { grid-template-columns: 1fr; }
  .todo-col { border-right: 0; border-bottom: 1px solid var(--border); }
  .todo-col:last-child { border-bottom: 0; }
}
</style>
