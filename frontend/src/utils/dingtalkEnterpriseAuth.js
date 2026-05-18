export function parseDingTalkCallbackParams(search = '') {
  const params = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search)
  return {
    code: params.get('code') || '',
    state: params.get('state') || '',
    error: params.get('error') || '',
  }
}

export function createDingTalkEnterpriseForm(payload = {}) {
  return {
    mode: 'app',
    app_key: payload.app_key || '',
    app_secret: '',
    corp_id: payload.corp_id || '',
    agent_id: payload.agent_id || '',
    callback_url: payload.callback_url || '',
    event_token: '',
    aes_key: '',
    enabled: payload.enabled !== false,
  }
}
