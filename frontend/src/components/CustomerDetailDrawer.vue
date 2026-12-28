<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from './Modal.vue'
import { notify } from '../notify'
import {
  contractStatusMap,
  customerLevelMap,
  fmtDate,
  fmtDateTime,
  fmtMoney,
  followMethodMap,
  paymentStatusMap,
  stageMap,
  statusLabel,
  statusTone,
} from '../utils'

const props = defineProps<{
  modelValue: boolean
  customerId: number | null
  meta: MetaData
  can: (perm: string) => boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'edit', customer: Row): void
  (e: 'manage-contacts', customer: Row): void
  (e: 'changed'): void
}>()

const loading = ref(false)
const error = ref('')
const detail = ref<Row | null>(null)
const activeTab = ref<'overview' | 'contacts' | 'followups' | 'opportunities' | 'contracts'>('overview')
const showFollowForm = ref(false)
const followSaving = ref(false)
const followError = ref('')
const followForm = ref({ method: 'phone', content: '', next_follow_at: '' })

const customer = computed(() => detail.value?.customer || null)
const stats = computed(() => detail.value?.stats || {})
const contacts = computed(() => (detail.value?.contacts || []) as Row[])
const followups = computed(() => (detail.value?.followups || []) as Row[])
const opportunities = computed(() => (detail.value?.opportunities || []) as Row[])
const contracts = computed(() => (detail.value?.contracts || []) as Row[])

async function load() {
  if (!props.customerId) return
  loading.value = true
  error.value = ''
  try {
    detail.value = await api.customerDetail(props.customerId)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function close() {
  emit('update:modelValue', false)
}

function openFollowForm() {
  followForm.value = { method: 'phone', content: '', next_follow_at: '' }
  followError.value = ''
  showFollowForm.value = true
}

async function saveFollow() {
  if (!props.customerId) return
  if (!followForm.value.content.trim()) {
    followError.value = '请填写跟进内容'
    return
  }
  followSaving.value = true
  followError.value = ''
  try {
    await api.createFollowUp({
      customer_id: props.customerId,
      method: followForm.value.method,
      content: followForm.value.content.trim(),
      next_follow_at: followForm.value.next_follow_at || null,
    })
    notify('跟进记录已添加')
    showFollowForm.value = false
    await load()
    emit('changed')
  } catch (e) {
    followError.value = e instanceof Error ? e.message : String(e)
  } finally {
    followSaving.value = false
  }
}

watch(
  () => [props.modelValue, props.customerId],
  ([open, id]) => {
    if (open && id) {
      activeTab.value = 'overview'
      showFollowForm.value = false
      load()
    }
  },
  { immediate: true },
)
</script>

<template>
  <Modal :open="modelValue" :title="customer ? `客户 360 · ${customer.name}` : '客户 360'" width="1080px" @close="close">
    <div v-if="loading && !detail" class="loading-line">正在加载客户全景信息…</div>
    <div v-else-if="error" class="alert">{{ error }}</div>
    <div v-else-if="detail && customer" class="c360">
      <div class="c360-head">
        <div class="c360-avatar">{{ String(customer.name || '客').slice(0, 1) }}</div>
        <div class="grow">
          <div class="c360-title-line">
            <h3>{{ customer.name }}</h3>
            <span class="badge" :class="statusTone(customerLevelMap, customer.level)">{{ statusLabel(customerLevelMap, customer.level) }}</span>
            <span class="badge" :class="customer.status === 'active' ? 'green' : 'gray'">{{ customer.status === 'active' ? '正常' : '停用' }}</span>
          </div>
          <div class="c360-meta">
            <span>{{ customer.code }}</span>
            <span>负责人：{{ customer.owner_name || '-' }}</span>
            <span>行业：{{ meta.dicts.customer_industry?.find((i) => i.value === customer.industry)?.label || customer.industry || '-' }}</span>
            <span>创建：{{ fmtDate(customer.created_at) }}</span>
          </div>
          <div v-if="(customer.tags || []).length" class="c360-tags">
            <span v-for="tag in customer.tags" :key="tag" class="tag">{{ tag }}</span>
          </div>
        </div>
        <div class="c360-actions">
          <button v-if="can('followup:write')" type="button" class="btn btn-primary btn-sm" @click="openFollowForm">+ 写跟进</button>
          <button v-if="can('customer:write')" type="button" class="btn btn-sm" @click="emit('manage-contacts', customer)">联系人管理</button>
          <button v-if="can('customer:write')" type="button" class="btn btn-sm" @click="emit('edit', customer)">编辑客户</button>
        </div>
      </div>

      <div class="c360-kpis">
        <div class="c360-kpi"><span>联系人</span><strong>{{ stats.contact_count ?? 0 }}</strong><small>位</small></div>
        <div class="c360-kpi"><span>在跟商机</span><strong>{{ stats.open_opportunity_count ?? 0 }}</strong><small>{{ fmtMoney(stats.open_opportunity_amount) }}</small></div>
        <div class="c360-kpi"><span>合同金额</span><strong>{{ fmtMoney(stats.contract_amount) }}</strong><small>{{ stats.contract_count ?? 0 }} 份合同</small></div>
        <div class="c360-kpi"><span>已回款</span><strong style="color: var(--green)">{{ fmtMoney(stats.received_amount) }}</strong><small>未回款 {{ fmtMoney(stats.unreceived_amount) }}</small></div>
      </div>

      <div v-if="showFollowForm" class="c360-follow-form">
        <div class="flex" style="justify-content: space-between; margin-bottom: 10px">
          <strong>新增跟进记录</strong>
          <button type="button" class="link-btn muted" @click="showFollowForm = false">收起</button>
        </div>
        <div v-if="followError" class="alert" style="margin-bottom: 10px">{{ followError }}</div>
        <div class="form-grid">
          <div class="field">
            <label>跟进方式</label>
            <select v-model="followForm.method" class="select">
              <option v-for="(label, value) in followMethodMap" :key="value" :value="value">{{ label }}</option>
            </select>
          </div>
          <div class="field"><label>下次跟进时间</label><input v-model="followForm.next_follow_at" class="input" type="datetime-local" /></div>
          <div class="field span-2"><label>跟进内容 <span class="req">*</span></label><textarea v-model="followForm.content" class="textarea" rows="3" placeholder="沟通内容、客户反馈与下一步计划" /></div>
        </div>
        <div class="form-actions" style="margin-top: 10px">
          <button type="button" class="btn btn-sm" @click="showFollowForm = false">取消</button>
          <button type="button" class="btn btn-primary btn-sm" :disabled="followSaving" @click="saveFollow">{{ followSaving ? '保存中…' : '保存跟进' }}</button>
        </div>
      </div>

      <div class="tabs c360-tabs">
        <button type="button" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">概览</button>
        <button type="button" :class="{ active: activeTab === 'contacts' }" @click="activeTab = 'contacts'">联系人 {{ contacts.length }}</button>
        <button type="button" :class="{ active: activeTab === 'followups' }" @click="activeTab = 'followups'">跟进记录 {{ followups.length }}</button>
        <button type="button" :class="{ active: activeTab === 'opportunities' }" @click="activeTab = 'opportunities'">商机 {{ opportunities.length }}</button>
        <button type="button" :class="{ active: activeTab === 'contracts' }" @click="activeTab = 'contracts'">合同回款 {{ contracts.length }}</button>
      </div>

      <div v-if="activeTab === 'overview'" class="c360-overview">
        <div class="c360-info-grid">
          <div><span>企业规模</span><strong>{{ meta.dicts.customer_scale?.find((i) => i.value === customer.scale)?.label || customer.scale || '-' }}</strong></div>
          <div><span>所在地区</span><strong>{{ customer.region || '-' }}</strong></div>
          <div><span>客户来源</span><strong>{{ meta.dicts.lead_source?.find((i) => i.value === customer.source)?.label || customer.source || '-' }}</strong></div>
          <div><span>最近更新</span><strong>{{ fmtDateTime(customer.updated_at) }}</strong></div>
        </div>
        <div class="c360-note">
          <span>备注</span>
          <p>{{ customer.remark || '暂无备注信息' }}</p>
        </div>
        <div v-if="followups.length" class="c360-latest">
          <div class="c360-section-title">最近跟进</div>
          <div v-for="row in followups.slice(0, 3)" :key="row.id" class="c360-timeline-item">
            <span class="c360-dot" />
            <div class="grow">
              <div class="flex" style="justify-content: space-between">
                <strong>{{ followMethodMap[row.method] || row.method }} · {{ row.owner_name || '-' }}</strong>
                <span class="muted" style="font-size: 11.5px">{{ fmtDateTime(row.created_at) }}</span>
              </div>
              <p>{{ row.content }}</p>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="activeTab === 'contacts'">
        <div class="table-wrap c360-table">
          <table class="table">
            <thead><tr><th>姓名</th><th>职务</th><th>电话</th><th>邮箱 / 微信</th><th>主联系人</th></tr></thead>
            <tbody>
              <tr v-for="row in contacts" :key="row.id">
                <td><span class="cell-main">{{ row.name }}</span></td>
                <td>{{ row.position || '-' }}</td>
                <td>{{ row.phone || '-' }}</td>
                <td><span class="cell-main" style="font-weight: 400">{{ row.email || '-' }}</span><span class="cell-sub">{{ row.wechat || '' }}</span></td>
                <td><span v-if="row.is_primary" class="badge blue">主联系人</span><span v-else class="muted">-</span></td>
              </tr>
              <tr v-if="!contacts.length"><td colspan="5" class="empty">暂无联系人</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-else-if="activeTab === 'followups'" class="c360-timeline">
        <div v-for="row in followups" :key="row.id" class="c360-timeline-item">
          <span class="c360-dot" />
          <div class="grow">
            <div class="flex" style="justify-content: space-between; flex-wrap: wrap">
              <strong>{{ followMethodMap[row.method] || row.method }} · {{ row.owner_name || '-' }}</strong>
              <span class="muted" style="font-size: 11.5px">{{ fmtDateTime(row.created_at) }}</span>
            </div>
            <p>{{ row.content }}</p>
            <span v-if="row.next_follow_at" class="cell-sub">下次跟进：{{ fmtDateTime(row.next_follow_at) }}</span>
          </div>
        </div>
        <div v-if="!followups.length" class="empty">暂无跟进记录</div>
      </div>

      <div v-else-if="activeTab === 'opportunities'">
        <div class="table-wrap c360-table">
          <table class="table">
            <thead><tr><th>商机名称</th><th>阶段</th><th class="num">预计金额</th><th>预计成交</th><th>负责人</th></tr></thead>
            <tbody>
              <tr v-for="row in opportunities" :key="row.id">
                <td><span class="cell-main">{{ row.name }}</span><span class="cell-sub">{{ row.code }}</span></td>
                <td><span class="badge" :class="statusTone(stageMap, row.stage)">{{ statusLabel(stageMap, row.stage) }}</span></td>
                <td class="num">{{ fmtMoney(row.amount) }}</td>
                <td>{{ fmtDate(row.expected_close_date) }}</td>
                <td>{{ row.owner_name || '-' }}</td>
              </tr>
              <tr v-if="!opportunities.length"><td colspan="5" class="empty">暂无商机</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-else-if="activeTab === 'contracts'" class="c360-contracts">
        <div v-for="row in contracts" :key="row.id" class="c360-contract">
          <div class="flex" style="justify-content: space-between; flex-wrap: wrap">
            <div>
              <strong>{{ row.contract_no }} · {{ row.name || '未命名合同' }}</strong>
              <div class="cell-sub">签订日期：{{ fmtDate(row.sign_date) }} · 负责人：{{ row.owner_name || '-' }}</div>
            </div>
            <span class="badge" :class="statusTone(contractStatusMap, row.status)">{{ statusLabel(contractStatusMap, row.status) }}</span>
          </div>
          <div class="c360-contract-money">
            <span>合同金额 <strong>{{ fmtMoney(row.amount) }}</strong></span>
            <span>已回款 <strong style="color: var(--green)">{{ fmtMoney(row.paid_amount) }}</strong></span>
            <span>未回款 <strong style="color: var(--amber)">{{ fmtMoney(row.unpaid_amount) }}</strong></span>
          </div>
          <div v-if="(row.payments || []).length" class="c360-payments">
            <div v-for="p in row.payments" :key="p.id" class="c360-payment-row">
              <span>{{ fmtMoney(p.amount) }}</span>
              <span>{{ fmtDate(p.due_date) }}</span>
              <span>{{ p.paid_date ? `已回款 ${fmtDate(p.paid_date)}` : '待回款' }}</span>
              <span class="badge" :class="statusTone(paymentStatusMap, p.status)">{{ statusLabel(paymentStatusMap, p.status) }}</span>
            </div>
          </div>
        </div>
        <div v-if="!contracts.length" class="empty">暂无合同</div>
      </div>
    </div>
  </Modal>
</template>

<style scoped>
.c360 { display: grid; gap: 14px; }
.c360-head { display: flex; align-items: flex-start; gap: 14px; flex-wrap: wrap; }
.c360-avatar {
  width: 48px; height: 48px; flex: none; display: grid; place-items: center;
  border-radius: 14px; background: var(--primary-soft); color: var(--primary);
  font-size: 19px; font-weight: 700;
}
.c360-title-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.c360-title-line h3 { margin: 0; font-size: 18px; font-weight: 700; }
.c360-meta { margin-top: 6px; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; color: var(--text-3); font-size: 12px; }
.c360-tags { margin-top: 6px; }
.c360-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.c360-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.c360-kpi {
  padding: 12px 14px; border: 1px solid var(--border); border-radius: 10px;
  background: var(--panel-2); display: grid; gap: 3px;
}
.c360-kpi span { color: var(--text-3); font-size: 11.5px; }
.c360-kpi strong { font-size: 18px; font-weight: 700; font-variant-numeric: tabular-nums; }
.c360-kpi small { color: var(--text-3); font-size: 11px; }
.c360-follow-form { padding: 14px; border: 1px solid var(--border); border-radius: 10px; background: var(--panel-2); }
.c360-tabs { margin-bottom: 0; align-self: flex-start; }
.c360-info-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.c360-info-grid > div { padding: 10px 12px; border: 1px solid var(--border); border-radius: 9px; display: grid; gap: 4px; }
.c360-info-grid span { color: var(--text-3); font-size: 11.5px; }
.c360-info-grid strong { color: var(--text); font-size: 12.5px; font-weight: 550; }
.c360-note { padding: 12px 14px; border: 1px solid var(--border); border-radius: 9px; }
.c360-note span { color: var(--text-3); font-size: 11.5px; }
.c360-note p { margin: 5px 0 0; color: var(--text-2); font-size: 12.5px; line-height: 1.6; white-space: pre-wrap; }
.c360-section-title { color: var(--text-2); font-size: 12.5px; font-weight: 600; margin-bottom: 8px; }
.c360-timeline { display: grid; gap: 10px; }
.c360-timeline-item { display: flex; gap: 10px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 9px; background: var(--panel-2); }
.c360-dot { flex: none; width: 8px; height: 8px; margin-top: 6px; border-radius: 50%; background: var(--primary); box-shadow: 0 0 0 3px var(--primary-soft); }
.c360-timeline-item p { margin: 5px 0 0; color: var(--text-2); font-size: 12.5px; line-height: 1.6; white-space: pre-wrap; }
.c360-table { border: 1px solid var(--border); border-radius: 9px; }
.c360-contracts { display: grid; gap: 10px; }
.c360-contract { padding: 12px 14px; border: 1px solid var(--border); border-radius: 10px; display: grid; gap: 9px; }
.c360-contract-money { display: flex; gap: 18px; flex-wrap: wrap; font-size: 12px; color: var(--text-2); }
.c360-contract-money strong { color: var(--text); font-size: 13px; margin-left: 4px; }
.c360-payments { border-top: 1px dashed var(--border); padding-top: 8px; display: grid; gap: 5px; }
.c360-payment-row { display: grid; grid-template-columns: 110px 100px 1fr auto; gap: 8px; align-items: center; font-size: 12px; color: var(--text-2); }
@media (max-width: 760px) {
  .c360-kpis, .c360-info-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .c360-payment-row { grid-template-columns: 1fr 1fr; }
}
</style>
