function toList(payload) {
  if (Array.isArray(payload)) return payload
  if (Array.isArray(payload?.items)) return payload.items
  if (Array.isArray(payload?.agents)) return payload.agents
  if (Array.isArray(payload?.templates)) return payload.templates
  if (Array.isArray(payload?.platforms)) return payload.platforms
  return []
}

export function summarizeAgentTemplates(payload = {}) {
  return toList(payload).map((item, index) => ({
    id: item.id || `template_${index}`,
    name: item.name || `模板 ${index + 1}`,
    type: item.type || 'general',
    tools: Array.isArray(item.config?.enabled_tools) ? item.config.enabled_tools.length : 0,
    model: item.config?.llm || item.model || 'kimi',
  }))
}

export function summarizeAgents(payload = {}) {
  return toList(payload).map((item, index) => ({
    id: item.id || `agent_${index}`,
    name: item.name || `Agent ${index + 1}`,
    type: item.agent_type || item.type || 'general',
    model: item.model || 'kimi-k2.5',
    tools: Array.isArray(item.enabled_tools) ? item.enabled_tools.length : 0,
    updatedAt: item.updated_at || item.created_at || '刚刚',
  }))
}

function resolvePlatformStatus(item) {
  if (item.connected) return '已连接'
  if (item.status === 'beta') return '测试中'
  return '待接入'
}

function resolvePlatformModeLabel(mode) {
  if (mode === 'app') return '企业应用'
  if (mode === 'robot') return '机器人'
  return '标准模式'
}

export function summarizePlatforms(payload = {}) {
  return toList(payload).map((item, index) => ({
    id: item.id || `platform_${index}`,
    name: item.name || item.platform || `平台 ${index + 1}`,
    status: resolvePlatformStatus(item),
    connected: Boolean(item.connected),
    enabled: item.enabled !== false,
    lastSync: item.last_sync || '未同步',
    lastTest: item.last_test_at || '未测试',
    webhook: item.webhook_url || '',
    mode: item.mode || 'standard',
    modeLabel: resolvePlatformModeLabel(item.mode || 'standard'),
  }))
}
