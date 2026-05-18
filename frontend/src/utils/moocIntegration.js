function normalizeText(value) {
  return String(value || '').trim()
}

export function buildMoocSyncPayload(form = {}) {
  const username = normalizeText(form.username)
  const password = normalizeText(form.password)

  return {
    username,
    password,
    login_id: username,
  }
}

export function resolveMoocAccountLabel({ form = {}, summary = {}, currentUser = null } = {}) {
  const preferred = [
    form.username,
    summary.syncedLoginId,
    currentUser?.email,
    currentUser?.username,
  ]

  return preferred.map(normalizeText).find(Boolean) || ''
}
