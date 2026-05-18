import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { platformGatewayApi } from '@/api'
import { createDingTalkEnterpriseForm } from '@/utils/dingtalkEnterpriseAuth'

export function useDingTalkEnterpriseApp(currentUserRef, isAdminRef) {
  const loading = ref(false)
  const saving = ref(false)
  const syncing = ref(false)
  const identitiesLoading = ref(false)
  const callbackLogsLoading = ref(false)
  const form = ref(createDingTalkEnterpriseForm())
  const status = ref({
    connected: false,
    identity_binding_count: 0,
    department_count: 0,
    user_count: 0,
    org_synced_at: null,
  })
  const identities = ref([])
  const callbackLogs = ref([])
  const appAuthUrl = ref('')

  async function loadEnterpriseConfig() {
    if (!isAdminRef.value) return

    loading.value = true
    try {
      const [configResponse, statusResponse] = await Promise.all([
        platformGatewayApi.getConfig('dingtalk'),
        platformGatewayApi.dingtalkAppStatus(),
      ])

      const config = configResponse?.data || {}
      const appStatus = statusResponse?.data || {}
      form.value = createDingTalkEnterpriseForm({
        app_key: config.app_key || appStatus.app_key || '',
        corp_id: config.corp_id || appStatus.corp_id || '',
        agent_id: config.agent_id || appStatus.agent_id || '',
        callback_url: config.callback_url || appStatus.callback_url || `${window.location.origin}/api/v1/adapt/gateway/dingtalk/app/callback/events`,
        enabled: config.enabled !== false,
      })
      form.value.app_secret = ''
      form.value.event_token = ''
      form.value.aes_key = ''
      status.value = {
        ...status.value,
        ...appStatus,
      }
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '企业应用配置加载失败')
    } finally {
      loading.value = false
    }
  }

  async function loadIdentities() {
    if (!isAdminRef.value) return

    identitiesLoading.value = true
    try {
      const response = await platformGatewayApi.dingtalkAppIdentities()
      identities.value = response?.data?.items || []
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '钉钉身份绑定列表加载失败')
      identities.value = []
    } finally {
      identitiesLoading.value = false
    }
  }

  async function loadCallbackLogs() {
    if (!isAdminRef.value) return

    callbackLogsLoading.value = true
    try {
      const response = await platformGatewayApi.dingtalkAppCallbackLogs()
      callbackLogs.value = response?.data?.items || []
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '钉钉回调日志加载失败')
      callbackLogs.value = []
    } finally {
      callbackLogsLoading.value = false
    }
  }

  async function saveEnterpriseConfig() {
    if (!isAdminRef.value) return

    saving.value = true
    try {
      await platformGatewayApi.saveConfig('dingtalk', {
        platform: 'dingtalk',
        mode: 'app',
        app_key: form.value.app_key?.trim() || '',
        app_secret: form.value.app_secret?.trim() || '',
        corp_id: form.value.corp_id?.trim() || '',
        agent_id: form.value.agent_id?.trim() || '',
        callback_url: form.value.callback_url?.trim() || '',
        event_token: form.value.event_token?.trim() || '',
        aes_key: form.value.aes_key?.trim() || '',
        enabled: Boolean(form.value.enabled),
      })
      ElMessage.success('企业应用配置已保存')
      await loadEnterpriseConfig()
      await loadIdentities()
      await loadCallbackLogs()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '企业应用配置保存失败')
    } finally {
      saving.value = false
    }
  }

  async function generateAuthUrl() {
    if (!isAdminRef.value) return

    try {
      const response = await platformGatewayApi.dingtalkAppAuthUrl({
        redirect_uri: `${window.location.origin}/app/dingtalk-auth/callback`,
        state: 'admin-console',
      })
      appAuthUrl.value = response?.data?.auth_url || ''
      ElMessage.success('免登地址已生成')
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '免登地址生成失败')
    }
  }

  async function syncOrganization() {
    if (!isAdminRef.value) return

    syncing.value = true
    try {
      await platformGatewayApi.dingtalkAppSyncOrg()
      ElMessage.success('组织架构同步已完成')
      await loadEnterpriseConfig()
      await loadIdentities()
      await loadCallbackLogs()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '组织架构同步失败')
    } finally {
      syncing.value = false
    }
  }

  watch(
    () => currentUserRef.value?.id,
    async (userId) => {
      if (!userId || !isAdminRef.value) return
      await loadEnterpriseConfig()
      await loadIdentities()
      await loadCallbackLogs()
    },
    { immediate: true },
  )

  return {
    form,
    status,
    identities,
    callbackLogs,
    appAuthUrl,
    loading,
    saving,
    syncing,
    identitiesLoading,
    callbackLogsLoading,
    saveEnterpriseConfig,
    generateAuthUrl,
    syncOrganization,
    loadCallbackLogs,
  }
}
