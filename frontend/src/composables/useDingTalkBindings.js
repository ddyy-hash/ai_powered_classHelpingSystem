import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { modelCredentialsApi, platformGatewayApi } from '@/api'
import { buildPlatformConfigPayload } from '@/utils/platformConfig'
import {
  buildDingTalkBindingViewModel,
  createDingTalkBindingForm,
} from '@/utils/dingtalkBindingViewModels'

export function useDingTalkBindings(currentUserRef, isAdminRef) {
  const loading = ref(false)
  const saving = ref(false)
  const testing = ref(false)
  const syncing = ref(false)
  const deleting = ref(false)
  const logsLoading = ref(false)
  const usersLoading = ref(false)
  const userOptions = ref([])
  const selectedUserId = ref('')
  const form = ref(createDingTalkBindingForm())
  const bindingMeta = ref(buildDingTalkBindingViewModel())
  const deliveryLogs = ref([])
  const appAuthUrl = ref('')

  const selectedUser = computed(() =>
    userOptions.value.find((item) => item.id === selectedUserId.value) || null,
  )

  function getTargetUserId() {
    return selectedUserId.value || currentUserRef.value?.id || ''
  }

  async function loadUsers() {
    if (!isAdminRef.value) {
      userOptions.value = currentUserRef.value ? [currentUserRef.value] : []
      selectedUserId.value = currentUserRef.value?.id || ''
      return
    }

    usersLoading.value = true
    try {
      const response = await modelCredentialsApi.listUsers()
      userOptions.value = response?.data?.items || []
      if (!selectedUserId.value && userOptions.value.length) {
        selectedUserId.value = currentUserRef.value?.id || userOptions.value[0].id
      }
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '用户列表加载失败')
      userOptions.value = currentUserRef.value ? [currentUserRef.value] : []
      selectedUserId.value = currentUserRef.value?.id || ''
    } finally {
      usersLoading.value = false
    }
  }

  async function loadBinding() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) {
      form.value = createDingTalkBindingForm()
      bindingMeta.value = buildDingTalkBindingViewModel()
      return
    }

    loading.value = true
    try {
      const response = isAdminRef.value
        ? await platformGatewayApi.getUserDingTalkBinding(targetUserId)
        : await platformGatewayApi.getMyDingTalkBinding()
      form.value = createDingTalkBindingForm(response?.data)
      bindingMeta.value = buildDingTalkBindingViewModel(response?.data)
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '钉钉绑定加载失败')
      form.value = createDingTalkBindingForm()
      bindingMeta.value = buildDingTalkBindingViewModel()
    } finally {
      loading.value = false
    }
  }

  async function loadLogs() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) {
      deliveryLogs.value = []
      return
    }

    logsLoading.value = true
    try {
      const response = isAdminRef.value
        ? await platformGatewayApi.getUserDingTalkBindingLogs(targetUserId)
        : await platformGatewayApi.getMyDingTalkBindingLogs()
      deliveryLogs.value = response?.data?.logs || []
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '钉钉日志加载失败')
      deliveryLogs.value = []
    } finally {
      logsLoading.value = false
    }
  }

  async function saveBinding() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) return

    saving.value = true
    try {
      const payload = buildPlatformConfigPayload('dingtalk', form.value)
      if (isAdminRef.value) {
        await platformGatewayApi.saveUserDingTalkBinding(targetUserId, payload)
      } else {
        await platformGatewayApi.saveMyDingTalkBinding(payload)
      }
      ElMessage.success('钉钉绑定已保存')
      appAuthUrl.value = ''
      await loadBinding()
      await loadLogs()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '钉钉绑定保存失败')
    } finally {
      saving.value = false
    }
  }

  async function deleteBinding() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) return

    deleting.value = true
    try {
      if (isAdminRef.value) {
        await platformGatewayApi.deleteUserDingTalkBinding(targetUserId)
      } else {
        await platformGatewayApi.deleteMyDingTalkBinding()
      }
      ElMessage.success('钉钉绑定已删除')
      appAuthUrl.value = ''
      await loadBinding()
      await loadLogs()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '钉钉绑定删除失败')
    } finally {
      deleting.value = false
    }
  }

  async function testBinding() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) return

    testing.value = true
    try {
      if (isAdminRef.value) {
        await platformGatewayApi.testUserDingTalkBinding(targetUserId)
      } else {
        await platformGatewayApi.testMyDingTalkBinding()
      }
      ElMessage.success('测试消息已发送')
      await loadLogs()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '测试消息发送失败')
    } finally {
      testing.value = false
    }
  }

  async function syncBinding() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) return

    syncing.value = true
    try {
      if (isAdminRef.value) {
        await platformGatewayApi.syncUserDingTalkBinding(targetUserId)
      } else {
        await platformGatewayApi.syncMyDingTalkBinding()
      }
      ElMessage.success('同步摘要已发送')
      await loadLogs()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '同步摘要发送失败')
    } finally {
      syncing.value = false
    }
  }

  async function generateAuthUrl() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) return

    const params = {
      redirect_uri: form.value.callback_url?.trim() || `${window.location.origin}/dingtalk/callback`,
      state: isAdminRef.value ? 'admin-console' : 'user-console',
    }

    try {
      const response = isAdminRef.value
        ? await platformGatewayApi.getUserDingTalkBindingAuthUrl(targetUserId, params)
        : await platformGatewayApi.getMyDingTalkBindingAuthUrl(params)
      appAuthUrl.value = response?.data?.auth_url || ''
      ElMessage.success('免登地址已生成')
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '免登地址生成失败')
    }
  }

  async function syncOrganization() {
    const targetUserId = getTargetUserId()
    if (!targetUserId) return

    try {
      if (isAdminRef.value) {
        await platformGatewayApi.syncUserDingTalkBindingOrg(targetUserId)
      } else {
        await platformGatewayApi.syncMyDingTalkBindingOrg()
      }
      ElMessage.success('组织架构同步任务已触发')
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '组织架构同步失败')
    }
  }

  watch(
    () => currentUserRef.value?.id,
    async (userId) => {
      if (!userId) return
      if (!selectedUserId.value) {
        selectedUserId.value = userId
      }
      await loadUsers()
      await loadBinding()
      await loadLogs()
    },
    { immediate: true },
  )

  watch(
    () => isAdminRef.value,
    async () => {
      await loadUsers()
      await loadBinding()
      await loadLogs()
    },
  )

  watch(selectedUserId, async (value) => {
    if (!value) return
    appAuthUrl.value = ''
    await loadBinding()
    await loadLogs()
  })

  return {
    form,
    bindingMeta,
    deliveryLogs,
    appAuthUrl,
    loading,
    saving,
    testing,
    syncing,
    deleting,
    logsLoading,
    usersLoading,
    userOptions,
    selectedUser,
    selectedUserId,
    loadBinding,
    loadLogs,
    saveBinding,
    deleteBinding,
    testBinding,
    syncBinding,
    generateAuthUrl,
    syncOrganization,
  }
}
