<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, type MetaData, type Row } from '../api'
import Modal from '../components/Modal.vue'
import CIcon from '../components/CIcon.vue'
import { notify } from '../notify'
import { fmtDateTime, followMethodMap, toDateTimeInput, truncate } from '../utils'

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
const filters = reactive({ keyword: '', method: '' })

const showForm = ref(false)
const saving = ref(false)
const formError = ref('')
const form = reactive<Row>({})
const targetType = ref<'customer' | 'lead' | 'opportunity'>('customer')
const customerOptions = ref<Row[]>([])
const leadOptions = ref<Row[]>([])
const opportunityOptions = ref<Row[]>([])

async function loadOptions() {
  try {
    const [customers, leads, opportunities] = await Promise.all([
      api.customers({ page: 1, page_size: 500 }),
      api.leads({ page: 1, page_size: 500 }),
      api.opportunities({ page: 1, page_size: 500 }),
    ])
    customerOptions.value = customers.items
    leadOptions.value = leads.items
    opportunityOptions.value = opportunities.items
  } catch {
    // 下拉选项加载失败不阻塞列表
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.followUps({ page: page.value, page_size: pageSize, ...filters })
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
  Object.assign(form, { id: 0, method: 'phone', content: '', next_follow_at: '', targetId: null })
  targetType.value = 'customer'
  formError.value = ''
  showForm.value = true
}

function openEdit(row: Row) {
  const type = row.opportunity_id ? 'opportunity' : row.customer_id ? 'customer' : 'lead'
  targetType.value = type
  const targetId = type === 'opportunity' ? row.opportunity_id : type === 'customer' ? row.customer_id : row.lead_id
  Object.assign(form, {
    id: row.id, method: row.method || 'phone', content: row.content || '',
    next_follow_at: toDateTimeInput(row.next_follow_at), targetId,
  })
  formError.value = ''
  showForm.value = true
}

const currentOptions = () => {
  if (targetType.value === 'lead') return leadOptions.value
  if (targetType.value === 'opportunity') return opportunityOptions.value
  return customerOptions.value
}

function optionLabelFor(type: 'customer' | 'lead' | 'opportunity', row: Row): string {
  if (type === 'lead') return `${row.name}（${row.code}）`
  if (type === 'opportunity') return `${row.name}（${row.customer_name || row.code}）`
  return `${row.name}（${row.code}）`
}

async function save() {
  formError.value = ''
  if (!form.targetId) { formError.value = '请选择关联对象'; return }
  if (!String(form.content || '').trim()) { formError.value = '请填写跟进内容'; return }
  saving.value = true
  try {
    const payload: Row = {
      lead_id: targetType.value === 'lead' ? Number(form.targetId) : null,
      customer_id: targetType.value === 'customer' ? Number(form.targetId) : null,
      opportunity_id: targetType.value === 'opportunity' ? Number(form.targetId) : null,
      method: form.method || 'phone',
      content: String(form.content).trim(),
      next_follow_at: form.next_follow_at ? form.next_follow_at : null,
    }
    if (form.id) await api.updateFollowUp(form.id, payload)
    else await api.createFollowUp(payload)
    notify(form.id ? '跟进记录已更新' : '跟进记录已添加')
    showForm.value = false
    await load()
  } catch (e) {
    formError.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}

async function remove(row: Row) {
  if (!window.confirm('确认删除该跟进记录？')) return
  try {
    await api.deleteFollowUp(row.id)
    notify('跟进记录已删除')
    await load()
  } catch (e) {
    notify(e instanceof Error ? e.message : String(e), 'error')
  }
}

onMounted(() => { load(); loadOptions() })
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1 class="page-title">销售跟进</h1>
        <p class="page-desc">记录客户、线索和商机的销售跟进过程与下次跟进计划。</p>
      </div>
      <div class="page-actions">
        <button v-if="can('followup:write')" type="button" class="btn btn-primary" @click="openCreate"><CIcon name="plus" :size="14" />新增跟进</button>
      </div>
    </div>

    <div class="toolbar">
      <input v-model="filters.keyword" class="input" placeholder="搜索跟进内容" @keyup.enter="search" />
      <select v-model="filters.method" class="select" aria-label="跟进方式">
        <option value="">全部方式</option>
        <option v-for="(label, value) in followMethodMap" :key="value" :value="value">{{ label }}</option>
      </select>
      <button type="button" class="btn btn-primary" @click="search">查询</button>
      <button type="button" class="btn" @click="filters.keyword = ''; filters.method = ''; search()">重置</button>
    </div>

    <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

    <section class="card">
      <div class="table-wrap">
        <table class="table">
          <thead><tr><th>跟进对象</th><th>方式</th><th>跟进内容</th><th>下次跟进</th><th>负责人</th><th>创建时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="row in items" :key="row.id">
              <td>
                <span class="cell-main">{{ row.customer_name || row.lead_name || row.opportunity_name || '-' }}</span>
                <span v-if="row.opportunity_name && row.customer_name" class="cell-sub">商机：{{ row.opportunity_name }}</span>
                <span v-else-if="row.lead_name" class="cell-sub">线索</span>
              </td>
              <td>{{ followMethodMap[row.method] || row.method }}</td>
              <td><span :title="row.content">{{ truncate(row.content, 42) }}</span></td>
              <td>{{ fmtDateTime(row.next_follow_at) }}</td>
              <td>{{ row.owner_name || '-' }}</td>
              <td>{{ fmtDateTime(row.created_at) }}</td>
              <td>
                <div class="actions">
                  <button v-if="can('followup:write')" type="button" class="link-btn" @click="openEdit(row)">编辑</button>
                  <button v-if="can('followup:write')" type="button" class="link-btn danger" @click="remove(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!loading && !items.length"><td colspan="7" class="empty">暂无跟进记录</td></tr>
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

    <Modal :open="showForm" :title="form.id ? '编辑跟进记录' : '新增跟进记录'" @close="showForm = false">
      <div v-if="formError" class="alert" style="margin-bottom: 12px">{{ formError }}</div>
      <div class="form-grid">
        <div class="field">
          <label>关联类型</label>
          <select v-model="targetType" class="select" @change="form.targetId = null">
            <option value="customer">客户</option>
            <option value="lead">线索</option>
            <option value="opportunity">商机</option>
          </select>
        </div>
        <div class="field">
          <label>关联对象 <span class="req">*</span></label>
          <select v-model="form.targetId" class="select">
            <option :value="null">请选择</option>
            <option v-for="option in currentOptions()" :key="option.id" :value="option.id">
              {{ optionLabelFor(targetType, option) }}
            </option>
          </select>
        </div>
        <div class="field">
          <label>跟进方式</label>
          <select v-model="form.method" class="select">
            <option v-for="(label, value) in followMethodMap" :key="value" :value="value">{{ label }}</option>
          </select>
        </div>
        <div class="field">
          <label>下次跟进时间</label>
          <input v-model="form.next_follow_at" class="input" type="datetime-local" />
        </div>
        <div class="field span-2">
          <label>跟进内容 <span class="req">*</span></label>
          <textarea v-model="form.content" class="textarea" rows="4" placeholder="记录沟通内容、客户反馈和下一步计划" />
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn" @click="showForm = false">取消</button>
        <button type="button" class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </div>
</template>
