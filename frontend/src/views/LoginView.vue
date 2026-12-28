<script setup lang="ts">
import { ref } from 'vue'
import { api, setToken, type UserInfo } from '../api'
import { notify } from '../notify'
import CIcon from '../components/CIcon.vue'

const emit = defineEmits<{ (e: 'logged-in', user: UserInfo): void }>()

const account = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function submit() {
  error.value = ''
  if (!account.value.trim()) {
    error.value = '请输入账号'
    return
  }
  if (!password.value) {
    error.value = '请输入密码'
    return
  }
  loading.value = true
  try {
    const data = await api.login(account.value.trim(), password.value)
    setToken(data.access_token)
    password.value = ''
    notify('登录成功')
    emit('logged-in', data.user)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <section class="login-hero">
      <div class="login-brand">
        <span class="brand-logo">CRM</span>
        <span>客户关系管理系统</span>
      </div>
      <div>
        <h1>让线索、客户与回款<br />清晰可控</h1>
        <p>面向中小微企业的客户关系管理平台，覆盖线索转化、客户档案、销售跟进、商机推进、合同回款台账与经营报表。</p>
        <div class="login-points">
          <div class="login-point">
            <span class="login-point-num">01</span>
            <div>
              <strong>线索到客户全流程</strong>
              <span class="point-desc">线索登记、分配、跟进、转客户，过程可追溯</span>
            </div>
          </div>
          <div class="login-point">
            <span class="login-point-num">02</span>
            <div>
              <strong>销售过程管理</strong>
              <span class="point-desc">联系人、跟进记录、商机看板与预计成交管理</span>
            </div>
          </div>
          <div class="login-point">
            <span class="login-point-num">03</span>
            <div>
              <strong>合同与回款台账</strong>
              <span class="point-desc">合同信息、回款计划、回款登记与逾期提示</span>
            </div>
          </div>
        </div>
      </div>
      <p style="margin: 0; color: #5d6b84; font-size: 12px;">客户关系管理系统 · 开发联调版本</p>
    </section>

    <section class="login-panel">
      <form class="login-card" @submit.prevent="submit">
        <h2>登录管理后台</h2>
        <p class="sub">使用 CRM 账号登录，管理线索、客户与销售数据。</p>
        <div v-if="error" class="alert" style="margin-bottom: 14px">
          <CIcon name="alert" :size="14" style="vertical-align: -2px; margin-right: 4px" />{{ error }}
        </div>
        <div class="field">
          <label for="login-account">账号 <span class="req">*</span></label>
          <input id="login-account" v-model.trim="account" class="input" placeholder="请输入账号" autocomplete="username" />
        </div>
        <div class="field">
          <label for="login-password">密码 <span class="req">*</span></label>
          <input id="login-password" v-model="password" class="input" type="password" placeholder="请输入密码" autocomplete="current-password" />
        </div>
        <button type="submit" class="btn btn-primary" style="width: 100%; margin-top: 4px" :disabled="loading">
          {{ loading ? '登录中…' : '登 录' }}
        </button>
        <p class="login-tip">开发环境默认账号及初始密码请查看项目 README 或部署配置。</p>
      </form>
    </section>
  </div>
</template>
