import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { modelCredentialsApi } from '@/api'
import { buildCredentialCards } from '@/utils/modelCredentialViewModels'

function createProviderForm(card = {}) {
  return {
    apiKey: '',
    baseUrl: card.baseUrl || '',
    defaultModel: card.defaultModel || '',
    isActive: card.isActive !== false,
  }
}

function buildSavePayload(form) {
  const payload = {
    base_url: form.baseUrl?.trim() || null,
    default_model: form.defaultModel?.trim() || null,
    is_active: Boolean(form.isActive),
  }

  if (form.apiKey?.trim()) {
    payload.api_key = form.apiKey.trim()
  }

  return payload
}

export function useModelCredentials(currentUserRef, isAdminRef) {
  const loading = ref(false)
  const savingProvider = ref('')
  const deletingProvider = ref('')
  const usersLoading = ref(false)
  const userOptions = ref([])
  const selectedUserId = ref('')
  const cards = ref(buildCredentialCards())
  const forms = reactive({})

  const selectedUser = computed(() =>
    userOptions.value.find((item) => item.id === selectedUserId.value) || null
  )

  function syncForms(nextCards) {
    nextCards.forEach((card) => {
      forms[card.provider] = createProviderForm(card)
    })
  }

  syncForms(cards.value)

  async function loadUsers() {
    if (!isAdminRef.value) {
      userOptions.value = currentUserRef.value ? [currentUserRef.value] : []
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
    } finally {
      usersLoading.value = false
    }
  }

  async function loadCredentials() {
    const targetUserId = selectedUserId.value || currentUserRef.value?.id
    if (!targetUserId) {
      cards.value = buildCredentialCards()
      syncForms(cards.value)
      return
    }

    loading.value = true
    try {
      const response = isAdminRef.value
        ? await modelCredentialsApi.userCredentials(targetUserId)
        : await modelCredentialsApi.mine()
      cards.value = buildCredentialCards(response?.data)
      syncForms(cards.value)
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '模型凭证加载失败')
      cards.value = buildCredentialCards()
      syncForms(cards.value)
    } finally {
      loading.value = false
    }
  }

  async function saveProvider(provider) {
    const form = forms[provider]
    if (!form) return

    savingProvider.value = provider
    try {
      const targetUserId = selectedUserId.value || currentUserRef.value?.id
      const payload = buildSavePayload(form)

      if (isAdminRef.value && targetUserId) {
        await modelCredentialsApi.saveUserCredential(targetUserId, provider, payload)
      } else {
        await modelCredentialsApi.saveMine(provider, payload)
      }

      ElMessage.success('模型凭证已保存')
      await loadCredentials()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '模型凭证保存失败')
    } finally {
      savingProvider.value = ''
    }
  }

  async function deleteProvider(provider) {
    deletingProvider.value = provider
    try {
      const targetUserId = selectedUserId.value || currentUserRef.value?.id
      if (isAdminRef.value && targetUserId) {
        await modelCredentialsApi.deleteUserCredential(targetUserId, provider)
      } else {
        await modelCredentialsApi.deleteMine(provider)
      }
      ElMessage.success('模型凭证已删除')
      await loadCredentials()
    } catch (error) {
      ElMessage.error(error?.response?.data?.detail || '模型凭证删除失败')
    } finally {
      deletingProvider.value = ''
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
      await loadCredentials()
    },
    { immediate: true }
  )

  watch(
    () => isAdminRef.value,
    async () => {
      await loadUsers()
      await loadCredentials()
    }
  )

  watch(selectedUserId, async (value) => {
    if (!value) return
    await loadCredentials()
  })

  return {
    cards,
    forms,
    loading,
    savingProvider,
    deletingProvider,
    userOptions,
    usersLoading,
    selectedUser,
    selectedUserId,
    saveProvider,
    deleteProvider,
  }
}
