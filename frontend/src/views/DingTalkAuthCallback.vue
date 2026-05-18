<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { platformGatewayApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { parseDingTalkCallbackParams } from '@/utils/dingtalkEnterpriseAuth'

const router = useRouter()
const authStore = useAuthStore()

const loading = ref(true)
const errorMessage = ref('')
const bindingRequired = ref(false)
const identity = ref(null)

async function handleCallback() {
  const { code, state, error } = parseDingTalkCallbackParams(window.location.search)
  if (error) {
    errorMessage.value = error
    loading.value = false
    return
  }
  if (!code) {
    errorMessage.value = '缺少钉钉授权 code'
    loading.value = false
    return
  }

  try {
    const response = authStore.isAuthenticated
      ? await platformGatewayApi.dingtalkAppAuthExchange({ code, state })
      : await platformGatewayApi.dingtalkAppLoginExchange({ code, state })

    const data = response?.data || {}
    if (data.binding_required) {
      bindingRequired.value = true
      identity.value = data.identity || null
      return
    }

    const tokenBundle = data.platform_tokens
    if (tokenBundle) {
      await authStore.applyTokenBundle(tokenBundle)
    }
    await router.replace('/dashboard')
  } catch (error) {
    errorMessage.value = error?.response?.data?.detail || '钉钉免登处理失败'
  } finally {
    loading.value = false
  }
}

onMounted(handleCallback)
</script>

<template>
  <div class="dingtalk-callback-page">
    <div class="dingtalk-callback-card">
      <h1>钉钉企业应用登录</h1>
      <p v-if="loading">正在处理钉钉登录，请稍候…</p>
      <template v-else-if="bindingRequired">
        <p>当前钉钉身份还没有绑定平台用户，请先联系管理员完成绑定。</p>
        <p v-if="identity?.nick">钉钉昵称：{{ identity.nick }}</p>
        <p v-if="identity?.union_id">UnionId：{{ identity.union_id }}</p>
      </template>
      <p v-else-if="errorMessage" class="error">{{ errorMessage }}</p>
      <p v-else>登录成功，正在进入平台…</p>
    </div>
  </div>
</template>

<style scoped>
.dingtalk-callback-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: linear-gradient(180deg, #eff6ff 0%, #f8fafc 100%);
}

.dingtalk-callback-card {
  width: min(560px, 100%);
  display: grid;
  gap: 14px;
  padding: 28px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(37, 99, 235, 0.12);
  box-shadow: 0 20px 60px rgba(15, 23, 42, 0.12);
}

.dingtalk-callback-card h1 {
  font-size: 28px;
}

.dingtalk-callback-card p {
  line-height: 1.7;
  color: var(--text-secondary);
}

.error {
  color: #b91c1c;
}
</style>
