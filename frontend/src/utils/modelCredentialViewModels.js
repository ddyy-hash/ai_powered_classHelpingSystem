const PROVIDER_ORDER = ['kimi', 'openai', 'anthropic', 'qwen', 'deepseek']

const PROVIDER_LABELS = {
  kimi: 'Kimi',
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  qwen: 'Qwen',
  deepseek: 'DeepSeek',
}

export function maskPlaceholder(value) {
  return value || '未绑定'
}

export function buildCredentialCards(payload = {}) {
  const items = Array.isArray(payload?.items) ? payload.items : Array.isArray(payload) ? payload : []
  const byProvider = new Map(items.map((item) => [item.provider, item]))

  return PROVIDER_ORDER.map((provider) => {
    const item = byProvider.get(provider) || {}
    return {
      provider,
      label: item.label || PROVIDER_LABELS[provider] || provider,
      hasKey: Boolean(item.has_key),
      maskedKey: maskPlaceholder(item.masked_key),
      baseUrl: item.base_url || '',
      defaultModel: item.default_model || '',
      source: item.source || 'none',
      isActive: item.is_active !== false,
      updatedAt: item.updated_at || '',
      updatedBy: item.updated_by || '',
    }
  })
}
