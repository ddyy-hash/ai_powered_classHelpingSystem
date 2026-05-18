import { normalizePlatformConfig } from './platformConfig.js'

function resolveSourceLabel(source) {
  if (source === 'user') return '用户绑定'
  if (source === 'system') return '系统兜底'
  return '未绑定'
}

export function createDingTalkBindingForm(payload = {}) {
  const normalized = normalizePlatformConfig('dingtalk', payload)
  return {
    ...normalized,
    webhook_url: '',
    sign_secret: '',
    app_key: '',
    app_secret: '',
    event_token: '',
    aes_key: '',
  }
}

export function buildDingTalkBindingViewModel(payload = {}) {
  return {
    source: payload.source || 'none',
    sourceLabel: resolveSourceLabel(payload.source || 'none'),
    webhookLabel: payload.masked_webhook_url || '未绑定',
    secretLabel: payload.masked_sign_secret || '未绑定',
    appKeyLabel: payload.masked_app_key || '未绑定',
    appSecretLabel: payload.masked_app_secret || '未绑定',
    hasWebhookUrl: Boolean(payload.has_webhook_url),
    hasSignSecret: Boolean(payload.has_sign_secret),
    hasAppKey: Boolean(payload.has_app_key),
    hasAppSecret: Boolean(payload.has_app_secret),
    updatedAt: payload.updated_at || null,
    updatedBy: payload.updated_by || null,
  }
}
