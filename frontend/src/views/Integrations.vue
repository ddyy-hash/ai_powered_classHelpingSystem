<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { platformGatewayApi } from '@/api'
import ChaoxingQrPanel from '@/components/integrations/ChaoxingQrPanel.vue'
import ChaoxingHomeworkPanel from '@/components/integrations/ChaoxingHomeworkPanel.vue'
import DingTalkConfigPanel from '@/components/integrations/DingTalkConfigPanel.vue'
import DingTalkEnterpriseAppPanel from '@/components/integrations/DingTalkEnterpriseAppPanel.vue'
import MoocQrPanel from '@/components/integrations/MoocQrPanel.vue'
import InfoState from '@/components/ui/InfoState.vue'
import PageHero from '@/components/ui/PageHero.vue'
import PanelCard from '@/components/ui/PanelCard.vue'
import { useChaoxingQrLogin } from '@/composables/useChaoxingQrLogin'
import { useDingTalkBindings } from '@/composables/useDingTalkBindings'
import { useDingTalkEnterpriseApp } from '@/composables/useDingTalkEnterpriseApp'
import { useMoocQrLogin } from '@/composables/useMoocQrLogin'
import { useAuthStore } from '@/stores/auth'
import { summarizePlatforms } from '@/utils/adminWorkspaces'
import { buildChaoxingEvaluationSummary } from '@/utils/chaoxingViewModels'
import { resolveMoocAccountLabel } from '@/utils/moocIntegration'
import { buildMoocEvaluationSummary } from '@/utils/moocViewModels'
import {
  buildPlatformConfigPayload,
  createPlatformForm,
  normalizePlatformConfig,
} from '@/utils/platformConfig'

const authStore = useAuthStore()

const platforms = ref([])
const selectedPlatform = ref(null)
const platformForm = ref(createPlatformForm())
const chaoxingTesting = ref(false)
const chaoxingSyncing = ref(false)
const chaoxingSummaryLoading = ref(false)
const chaoxingSummary = ref(buildChaoxingEvaluationSummary())
const moocSyncing = ref(false)
const moocSummaryLoading = ref(false)
const moocSummary = ref(buildMoocEvaluationSummary())

const isAdmin = computed(() => authStore.user?.role === 'admin')
const isDingtalk = computed(() => selectedPlatform.value?.id === 'dingtalk')
const isChaoxing = computed(() => selectedPlatform.value?.id === 'chaoxing')
const isMooc = computed(() => selectedPlatform.value?.id === 'mooc')
const currentPlatformUserLabel = computed(() => authStore.user?.username || authStore.user?.email || '')
const currentMoocAccountLabel = computed(() => resolveMoocAccountLabel({
  form: platformForm.value,
  summary: moocSummary.value,
  currentUser: authStore.user,
}))
const moocPanelSummary = computed(() => ({
  ...moocSummary.value,
  connected: Boolean(platformForm.value?.connected || moocSummary.value.connected),
  hasSession: Boolean(platformForm.value?.has_session || moocSummary.value.hasSession),
  authMode: platformForm.value?.auth_mode || moocSummary.value.authMode || 'none',
  sessionBoundAt: platformForm.value?.session_bound_at || moocSummary.value.sessionBoundAt || '',
  syncedLoginId: moocSummary.value.syncedLoginId || platformForm.value?.username || '',
  lastError: moocSummary.value.lastError || platformForm.value?.last_error || '',
}))

const {
  form: dingtalkForm,
  bindingMeta,
  deliveryLogs,
  appAuthUrl,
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
} = useDingTalkBindings(
  computed(() => authStore.user),
  isAdmin,
)

const {
  form: enterpriseForm,
  status: enterpriseStatus,
  identities,
  callbackLogs,
  appAuthUrl: enterpriseAuthUrl,
  loading: enterpriseLoading,
  saving: enterpriseSaving,
  syncing: enterpriseSyncing,
  identitiesLoading,
  callbackLogsLoading,
  saveEnterpriseConfig,
  generateAuthUrl: generateEnterpriseAuthUrl,
  syncOrganization: syncEnterpriseOrganization,
} = useDingTalkEnterpriseApp(
  computed(() => authStore.user),
  isAdmin,
)

const {
  qrSession,
  qrLoading,
  qrPolling,
  qrError,
  qrCountdownLabel,
  startQrLogin,
  resetQrSession,
  refreshQr,
} = useChaoxingQrLogin({
  onConfirmed: async (payload) => {
    chaoxingSummary.value = buildChaoxingEvaluationSummary(payload)
    syncChaoxingSummaryWithBinding()
    ElMessage.success('超星扫码绑定成功，后续将复用这份登录会话')
  },
  onExpired: async () => {
    syncChaoxingSummaryWithBinding()
  },
  onError: async (error) => {
    ElMessage.error(error?.response?.data?.detail || '超星扫码状态轮询失败')
  },
})

const {
  qrSession: moocQrSession,
  qrLoading: moocQrLoading,
  qrPolling: moocQrPolling,
  qrError: moocQrError,
  qrCountdownLabel: moocQrCountdownLabel,
  startQrLogin: startMoocQrLogin,
  resetQrSession: resetMoocQrSession,
  refreshQr: refreshMoocQr,
} = useMoocQrLogin({
  onConfirmed: async (payload) => {
    moocSummary.value = buildMoocEvaluationSummary(payload)
    platformForm.value = {
      ...platformForm.value,
      has_session: true,
      connected: true,
      auth_mode: 'qr',
      session_bound_at: payload.session_bound_at || new Date().toISOString(),
    }
    syncMoocSummaryWithBinding()
    ElMessage.success('MOOC 扫码绑定成功，后续同步课程将复用该登录会话')
  },
  onExpired: async () => {
    syncMoocSummaryWithBinding()
  },
  onError: async (error) => {
    ElMessage.error(error?.response?.data?.detail || 'MOOC 扫码状态轮询失败')
  },
})

async function loadPlatforms() {
  try {
    const response = await platformGatewayApi.list()
    platforms.value = summarizePlatforms(response?.data)

    if (!selectedPlatform.value && platforms.value.length) {
      await selectPlatform(platforms.value[0])
    }
  } catch {
    platforms.value = []
  }
}

function syncDingtalkSummaryWithBinding() {
  const target = platforms.value.find((item) => item.id === 'dingtalk')
  if (!target) return

  const connected = Boolean(
    dingtalkForm.value.enabled &&
    (
      (dingtalkForm.value.mode === 'robot' && bindingMeta.value.hasWebhookUrl) ||
      (dingtalkForm.value.mode === 'app' && bindingMeta.value.hasAppKey)
    ),
  )

  target.connected = connected
  target.status = connected ? '已连接' : '待接入'
}

function resolveChaoxingStatusLabel() {
  const hasBinding = Boolean(chaoxingSummary.value.hasSession || platformForm.value?.has_session || platformForm.value?.has_credentials || platformForm.value?.username)
  if (!hasBinding) return '待接入'
  if (chaoxingSummary.value.connected && chaoxingSummary.value.syncStatus === 'completed') return '已同步'
  if (chaoxingSummary.value.connected) return '已连接'
  if (chaoxingSummary.value.hasSession) return '已绑定'
  if (chaoxingSummary.value.lastTestStatus === 'failed' || chaoxingSummary.value.lastError) return '异常'
  return '待验证'
}

function syncChaoxingSummaryWithBinding() {
  const target = platforms.value.find((item) => item.id === 'chaoxing')
  if (!target) return
  target.connected = Boolean(chaoxingSummary.value.connected)
  target.status = resolveChaoxingStatusLabel()
  target.lastSync = chaoxingSummary.value.lastSyncAt || target.lastSync
  target.lastTest = chaoxingSummary.value.lastTestAt || target.lastTest
}

async function selectPlatform(item) {
  selectedPlatform.value = item
  chaoxingSummary.value = buildChaoxingEvaluationSummary()
  moocSummary.value = buildMoocEvaluationSummary()
  if (item.id !== 'chaoxing') {
    resetQrSession()
  }
  if (item.id !== 'mooc') {
    resetMoocQrSession()
  }

  if (item.id === 'dingtalk') {
    await loadBinding()
    await loadLogs()
    syncDingtalkSummaryWithBinding()
    return
  }

  try {
    const response = await platformGatewayApi.getConfig(item.id)
    platformForm.value = normalizePlatformConfig(item.id, response?.data)
  } catch {
    platformForm.value = createPlatformForm(item.id)
  }

  if (item.id === 'chaoxing') {
    await loadChaoxingSummary()
    syncChaoxingSummaryWithBinding()
    return
  }

  if (item.id === 'mooc') {
    await loadMoocSummary()
  }
}

async function savePlatformConfig() {
  if (!selectedPlatform.value || selectedPlatform.value.id === 'dingtalk') return

  try {
    const payload = {
      platform: selectedPlatform.value.id,
      ...buildPlatformConfigPayload(selectedPlatform.value.id, platformForm.value),
    }
    await platformGatewayApi.saveConfig(selectedPlatform.value.id, payload)
    ElMessage.success('平台配置已保存')
    await loadPlatforms()
  } catch {
    ElMessage.error('平台配置保存失败')
  }
}

async function loadChaoxingSummary() {
  chaoxingSummaryLoading.value = true
  try {
    const response = await platformGatewayApi.chaoxingSummary()
    chaoxingSummary.value = buildChaoxingEvaluationSummary(response?.data || {})
  } catch {
    chaoxingSummary.value = buildChaoxingEvaluationSummary()
  } finally {
    chaoxingSummaryLoading.value = false
  }
}

async function handleStartChaoxingQr() {
  try {
    await startQrLogin({
      pcrefer: `${window.location.origin}/integrations`,
    })
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '生成超星二维码失败')
  }
}

async function loadMoocSummary() {
  moocSummaryLoading.value = true
  try {
    const response = await platformGatewayApi.moocSummary()
    moocSummary.value = buildMoocEvaluationSummary(response?.data || {})
  } catch {
    moocSummary.value = buildMoocEvaluationSummary()
  } finally {
    moocSummaryLoading.value = false
  }
  syncMoocSummaryWithBinding()
}

function syncMoocSummaryWithBinding() {
  const target = platforms.value.find((item) => item.id === 'mooc')
  if (!target) return

  const hasBinding = Boolean(
    platformForm.value?.has_session
    || platformForm.value?.has_credentials
    || platformForm.value?.username
    || moocSummary.value.hasSession
    || moocSummary.value.syncedLoginId
  )
  target.connected = hasBinding
  target.status = moocSummary.value.courseCount
    ? '已同步'
    : hasBinding
      ? '已连接'
      : '待接入'
  target.lastSync = moocSummary.value.updatedAt || target.lastSync
}

async function handleStartMoocQr() {
  try {
    await startMoocQrLogin({
      return_url: `${window.location.origin}/integrations`,
    })
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '生成 MOOC 二维码失败')
  }
}

async function syncMoocCatalog() {
  moocSyncing.value = true
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), 60000)  // 60s 超时
  try {
    if (!moocPanelSummary.value.hasSession) {
      throw new Error('请先扫码绑定中国大学 MOOC 长期会话')
    }
    const response = await platformGatewayApi.moocSync({}, { signal: controller.signal })
    const courseCount = response?.data?.course_count || 0
    const openUid = response?.data?.open_uid || ''
    ElMessage.success(
      openUid
        ? `MOOC 已同步 ${courseCount} 门课程，并抓取到当前账号的学习快照`
        : `MOOC 已同步 ${courseCount} 门课程`,
    )
    await loadMoocSummary()
  } catch (error) {
    if (error?.name === 'AbortError' || error?.code === 'ERR_CANCELED') {
      ElMessage.error('MOOC 同步超时（超过60秒），请检查网络后重试')
    } else {
      ElMessage.error(error?.response?.data?.detail || error?.message || 'MOOC 课程目录同步失败')
    }
  } finally {
    clearTimeout(timeoutId)
    moocSyncing.value = false
  }
}

async function testChaoxingConnection() {
  chaoxingTesting.value = true
  try {
    const response = await platformGatewayApi.chaoxingTest()
    chaoxingSummary.value = buildChaoxingEvaluationSummary(response?.data || {})
    ElMessage.success('超星账号连接测试成功')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '超星账号连接测试失败')
    try {
      const configResponse = await platformGatewayApi.getConfig('chaoxing')
      platformForm.value = normalizePlatformConfig('chaoxing', configResponse?.data)
    } catch {
      // keep the current form values
    }
    await loadChaoxingSummary()
  } finally {
    syncChaoxingSummaryWithBinding()
    chaoxingTesting.value = false
  }
}

async function syncChaoxingCatalog() {
  chaoxingSyncing.value = true
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), 90000)  // 90s 超时（超星抓取慢）
  try {
    const response = await platformGatewayApi.chaoxingSync({}, { signal: controller.signal })
    chaoxingSummary.value = buildChaoxingEvaluationSummary(response?.data || {})
    const hwCount = chaoxingSummary.value.homeworkCount || 0
    const msg = hwCount
      ? `超星已同步 ${chaoxingSummary.value.courseCount} 门课程，${hwCount} 条作业`
      : `超星已同步 ${chaoxingSummary.value.courseCount} 门课程`
    ElMessage.success(msg)
  } catch (error) {
    if (error?.name === 'AbortError' || error?.code === 'ERR_CANCELED') {
      ElMessage.error('超星同步超时（超过90秒），请检查网络后重试')
    } else {
      ElMessage.error(error?.response?.data?.detail || '超星课程同步失败')
    }
    await loadChaoxingSummary()
  } finally {
    clearTimeout(timeoutId)
    syncChaoxingSummaryWithBinding()
    chaoxingSyncing.value = false
  }
}

function handleHomeworkImported({ homeworkId, courseName }) {
  ElMessage.success(`${courseName || '作业'} 已导入，AI 批改已启动 (ID: ${homeworkId.slice(0, 8)}…)`)
}

async function handleSaveDingTalkBinding() {
  await saveBinding()
  syncDingtalkSummaryWithBinding()
}

async function handleDeleteDingTalkBinding() {
  await deleteBinding()
  syncDingtalkSummaryWithBinding()
}

async function handleTestDingTalkBinding() {
  await testBinding()
  await loadLogs()
}

async function handleSyncDingTalkBinding() {
  await syncBinding()
  await loadLogs()
}

async function handleSavePlatformConfig() {
  const platformId = selectedPlatform.value?.id
  await savePlatformConfig()
  if (!platformId) return

  try {
    const response = await platformGatewayApi.getConfig(platformId)
    platformForm.value = normalizePlatformConfig(platformId, response?.data)
  } catch {
    // keep current form values
  }

  if (platformId === 'chaoxing') {
    await loadChaoxingSummary()
    syncChaoxingSummaryWithBinding()
  }

  if (platformId === 'mooc') {
    await loadMoocSummary()
    syncMoocSummaryWithBinding()
  }
}

onMounted(async () => {
  if (!authStore.user) {
    await authStore.fetchUserInfo()
  }
  await loadPlatforms()
})
</script>

<template>
  <div class="workspace-page">
    <PageHero
      eyebrow="Admin Workspace"
      title="平台接入"
      description="统一管理超星、钉钉等教学平台的接入状态。钉钉现已支持按用户隔离绑定，管理员可代管其他用户。"
    />

    <div class="workspace-split integrations-layout">
      <PanelCard
        title="平台状态"
        subtitle="查看当前接入状态，并选择需要编辑的平台。"
      >
        <div v-if="platforms.length" class="resource-list">
          <button
            v-for="item in platforms"
            :key="item.id"
            type="button"
            class="integration-item"
            :class="{ active: selectedPlatform?.id === item.id }"
            @click="selectPlatform(item)"
          >
            <strong>{{ item.name }}</strong>
            <p>{{ item.status }} · 最近测试：{{ item.lastTest }} · 最近同步：{{ item.lastSync }}</p>
            <small>{{ item.modeLabel }}</small>
          </button>
        </div>
        <InfoState
          v-else
          title="暂无平台"
          description="平台列表加载失败时，这里会显示空状态。"
        />
      </PanelCard>

      <div class="workspace-stack">
        <DingTalkConfigPanel
          v-if="isDingtalk"
          v-model="dingtalkForm"
          :platform-name="selectedPlatform?.name || '钉钉'"
          :is-admin="isAdmin"
          :user-options="userOptions"
          :selected-user-id="selectedUserId"
          :selected-user="selectedUser"
          :users-loading="usersLoading"
          :binding-meta="bindingMeta"
          :delivery-logs="deliveryLogs"
          :logs-loading="logsLoading"
          :app-auth-url="appAuthUrl"
          :saving="saving"
          :testing="testing"
          :syncing="syncing"
          :deleting="deleting"
          @update:selected-user-id="selectedUserId = $event"
          @save="handleSaveDingTalkBinding"
          @test="handleTestDingTalkBinding"
          @sync="handleSyncDingTalkBinding"
          @refresh-logs="loadLogs"
          @generate-auth-url="generateAuthUrl"
          @sync-org="syncOrganization"
          @delete-binding="handleDeleteDingTalkBinding"
        />

        <DingTalkEnterpriseAppPanel
          v-if="isDingtalk && isAdmin"
          :form="enterpriseForm"
          :status="enterpriseStatus"
          :identities="identities"
          :callback-logs="callbackLogs"
          :app-auth-url="enterpriseAuthUrl"
          :loading="enterpriseLoading"
          :saving="enterpriseSaving"
          :syncing="enterpriseSyncing"
          :identities-loading="identitiesLoading"
          :callback-logs-loading="callbackLogsLoading"
          @save="saveEnterpriseConfig"
          @generate-auth-url="generateEnterpriseAuthUrl"
          @sync-org="syncEnterpriseOrganization"
        />

        <PanelCard
          v-else-if="isChaoxing"
          title="超星学习通"
          subtitle="改为扫码绑定长期会话，后续测试连接和同步课程都直接复用该登录态。"
        >
          <ChaoxingQrPanel
            :enabled="platformForm.enabled"
            :user-label="currentPlatformUserLabel"
            :summary="chaoxingSummary"
            :qr-session="qrSession"
            :qr-loading="qrLoading"
            :qr-polling="qrPolling"
            :qr-error="qrError"
            :qr-countdown-label="qrCountdownLabel"
            :status-label="selectedPlatform?.status || resolveChaoxingStatusLabel()"
            :testing="chaoxingTesting"
            :syncing="chaoxingSyncing"
            @update:enabled="platformForm.enabled = $event"
            @save="handleSavePlatformConfig"
            @start-qr="handleStartChaoxingQr"
            @test="testChaoxingConnection"
            @sync="syncChaoxingCatalog"
          />
          <ChaoxingHomeworkPanel
            :homework="chaoxingSummary.homework || []"
            :courses="chaoxingSummary.courses || []"
            :has-session="chaoxingSummary.hasSession"
            @imported="handleHomeworkImported"
          />
        </PanelCard>

        <PanelCard
          v-else-if="isMooc"
          title="中国大学 MOOC"
          subtitle="改为扫码绑定长期会话，后续同步课程将直接复用该 MOOC 登录态。"
        >
          <div v-if="moocSummaryLoading" class="logs-empty">正在加载最近一次 MOOC 同步结果…</div>
          <MoocQrPanel
            v-else
            :enabled="platformForm.enabled"
            :user-label="currentMoocAccountLabel || currentPlatformUserLabel"
            :summary="moocPanelSummary"
            :qr-session="moocQrSession"
            :qr-loading="moocQrLoading"
            :qr-polling="moocQrPolling"
            :qr-error="moocQrError"
            :qr-countdown-label="moocQrCountdownLabel"
            :status-label="selectedPlatform?.status || '待接入'"
            :syncing="moocSyncing"
            @update:enabled="platformForm.enabled = $event"
            @save="handleSavePlatformConfig"
            @start-qr="handleStartMoocQr"
            @sync="syncMoocCatalog"
          />
        </PanelCard>

        <PanelCard
          v-else
          title="平台配置"
          subtitle="通用平台先支持 API Key / Secret 方式接入。"
        >
          <div v-if="selectedPlatform" class="workspace-stack">
            <div class="form-grid columns-2">
              <div class="field-block">
                <label>平台</label>
                <input :value="selectedPlatform.name" type="text" readonly />
              </div>

              <div class="field-block">
                <label>状态</label>
                <input :value="selectedPlatform.status" type="text" readonly />
              </div>
            </div>

            <div class="form-grid columns-2">
              <div class="field-block">
                <label>API Key</label>
                <input v-model="platformForm.api_key" type="text" placeholder="请输入 API Key" />
              </div>

              <div class="field-block">
                <label>API Secret</label>
                <input v-model="platformForm.api_secret" type="text" placeholder="请输入 API Secret" />
              </div>
            </div>

            <label class="integration-switch">
              <input v-model="platformForm.enabled" type="checkbox" />
              <span>启用该平台</span>
            </label>

            <div class="hero-actions">
              <button type="button" class="btn-primary" @click="handleSavePlatformConfig">
                保存配置
              </button>
            </div>
          </div>

          <InfoState
            v-else
            title="请选择平台"
            description="先从左侧选择一个平台，再编辑接入配置。"
          />
        </PanelCard>

        <PanelCard
          title="接入说明"
          subtitle="钉钉支持用户隔离绑定、管理员代管和系统兜底回退。"
        >
          <div class="timeline-list">
            <div class="timeline-item">
              <h4>用户级绑定优先</h4>
              <p>当前用户绑定存在时，测试发送、同步摘要和自动通知都会优先使用用户自己的钉钉配置。</p>
            </div>

            <div class="timeline-item">
              <h4>系统默认兜底</h4>
              <p>如果某个用户还没有自己的钉钉绑定，系统会继续使用现有平台级配置作为兜底来源。</p>
            </div>

            <div class="timeline-item">
              <h4>管理员代管</h4>
              <p>管理员可以在同一页面切换目标用户，查看掩码后的绑定状态，并为其他用户代填或覆盖钉钉配置。</p>
            </div>
          </div>
        </PanelCard>
      </div>
    </div>
  </div>
</template>

<style scoped>
.integrations-layout {
  grid-template-columns: 320px minmax(0, 1fr);
}

.integration-item {
  width: 100%;
  display: grid;
  gap: 8px;
  text-align: left;
  padding: 14px 16px;
  border-radius: 18px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: rgba(255, 255, 255, 0.55);
}

.integration-item.active {
  border-color: rgba(37, 99, 235, 0.25);
  background: rgba(37, 99, 235, 0.06);
}

.integration-item strong {
  color: var(--text-primary);
}

.integration-item p,
.integration-item small {
  color: var(--text-secondary);
  line-height: 1.6;
}

.integration-switch {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.logs-empty {
  padding: 16px 18px;
  border-radius: 18px;
  background: rgba(15, 23, 42, 0.04);
  color: var(--text-secondary);
}

.notice-meta {
  display: block;
  margin-top: 8px;
  color: var(--text-secondary);
  line-height: 1.6;
}

@media (max-width: 1080px) {
  .integrations-layout {
    grid-template-columns: 1fr;
  }
}
</style>
