import { computed, onBeforeUnmount, ref } from 'vue'
import { platformGatewayApi } from '@/api'

const POLL_INTERVAL_MS = 3000
const MAX_POLL_DURATION_MS = 3 * 60 * 1000
const COUNTDOWN_INTERVAL_MS = 1000

export function useMoocQrLogin(options = {}) {
  const qrSession     = ref(null)
  const qrLoading     = ref(false)
  const qrPolling     = ref(false)
  const qrError       = ref('')
  const qrSecondsLeft = ref(0)

  let pollTimer      = null
  let countdownTimer = null
  let pollStartedAt  = 0
  let _polling       = false

  function _startCountdown(expiresAt) {
    _stopCountdown()
    if (!expiresAt) return
    const expireMs = new Date(expiresAt).getTime()
    function tick() {
      const left = Math.max(0, Math.round((expireMs - Date.now()) / 1000))
      qrSecondsLeft.value = left
      if (left <= 0) {
        _stopCountdown()
        if (qrPolling.value) {
          stopPolling()
          qrError.value = 'MOOC 二维码已失效，请重新获取'
        }
      }
    }
    tick()
    countdownTimer = setInterval(tick, COUNTDOWN_INTERVAL_MS)
  }

  function _stopCountdown() {
    if (countdownTimer) { clearInterval(countdownTimer); countdownTimer = null }
  }

  function stopPolling() {
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null }
    _stopCountdown()
    qrPolling.value = false
    _polling = false
    qrSecondsLeft.value = 0
  }

  async function _doPoll() {
    if (!qrPolling.value || !qrSession.value?.sessionId) return

    if (Date.now() - pollStartedAt >= MAX_POLL_DURATION_MS) {
      stopPolling()
      qrError.value = 'MOOC 二维码已超时，请重新获取'
      return
    }

    if (_polling) {
      pollTimer = setTimeout(_doPoll, POLL_INTERVAL_MS)
      return
    }

    _polling = true
    try {
      const response = await platformGatewayApi.moocQrStatus(qrSession.value.sessionId)
      const payload = response?.data || {}
      qrSession.value = {
        ...qrSession.value,
        state:     payload.state || qrSession.value.state,
        connected: Boolean(payload.has_session || payload.connected),
      }

      if (payload.state === 'confirmed') {
        stopPolling()
        qrError.value = ''
        if (typeof options.onConfirmed === 'function') await options.onConfirmed(payload)
        return
      }

      if (payload.state === 'expired') {
        stopPolling()
        qrError.value = payload.message || 'MOOC 二维码已失效，请重新获取'
        if (typeof options.onExpired === 'function') await options.onExpired(payload)
        return
      }
    } catch (error) {
      qrSession.value = { ...qrSession.value, _errCount: ((qrSession.value?._errCount) || 0) + 1 }
      if ((qrSession.value?._errCount || 0) >= 3) {
        stopPolling()
        qrError.value = error?.response?.data?.detail || 'MOOC 扫码状态轮询失败，请重试'
        if (typeof options.onError === 'function') await options.onError(error)
        return
      }
    } finally {
      _polling = false
    }

    if (qrPolling.value) {
      pollTimer = setTimeout(_doPoll, POLL_INTERVAL_MS)
    }
  }

  function startPolling() {
    stopPolling()
    qrPolling.value = true
    pollStartedAt = Date.now()
    pollTimer = setTimeout(_doPoll, POLL_INTERVAL_MS)
  }

  async function startQrLogin(payload = {}) {
    qrLoading.value = true
    qrError.value = ''
    try {
      const response = await platformGatewayApi.moocQrStart(payload)
      const data = response?.data || {}
      qrSession.value = {
        sessionId:  data.session_id  || '',
        qrDataUrl:  data.qr_data_url || '',
        qrUrl:      data.qr_url      || '',
        expiresAt:  data.expires_at  || '',
        state:      data.state       || 'pending',
        connected:  false,
        _errCount:  0,
      }
      _startCountdown(data.expires_at)
      startPolling()
      return data
    } finally {
      qrLoading.value = false
    }
  }

  function resetQrSession() {
    stopPolling()
    qrSession.value = null
    qrError.value = ''
    qrSecondsLeft.value = 0
  }

  async function refreshQr(payload = {}) {
    resetQrSession()
    return startQrLogin(payload)
  }

  const qrCountdownLabel = computed(() => {
    if (!qrPolling.value || qrSecondsLeft.value <= 0) return ''
    const m = Math.floor(qrSecondsLeft.value / 60)
    const s = qrSecondsLeft.value % 60
    return `${m}:${String(s).padStart(2, '0')}`
  })

  onBeforeUnmount(() => stopPolling())

  return {
    qrSession,
    qrLoading,
    qrPolling,
    qrError,
    qrSecondsLeft,
    qrCountdownLabel,
    startQrLogin,
    pollStatus: _doPoll,
    resetQrSession,
    stopPolling,
    refreshQr,
  }
}
