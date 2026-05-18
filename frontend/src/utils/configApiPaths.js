export function buildConfigGetPath(key, options = {}) {
  const env = options.env || 'development'
  return `/config/${env}/${key}`
}

export function buildConfigSetPath(key, options = {}) {
  const env = options.env || 'development'
  return `/config/${env}/${key}`
}

export function buildConfigCreatePayload(key, value, options = {}) {
  return {
    key,
    value,
    env: options.env || 'development',
    group: options.group,
    description: options.description,
  }
}
