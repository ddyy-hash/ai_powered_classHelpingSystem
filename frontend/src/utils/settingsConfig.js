const SETTINGS_ENV = 'development'
const SETTINGS_GROUP = 'frontend_settings'

export function buildSettingsConfigEntries(sections) {
  return [
    { key: 'settings_notifications', value: sections.notifications, env: SETTINGS_ENV, group: SETTINGS_GROUP, description: 'notification settings' },
    { key: 'settings_appearance', value: sections.appearance, env: SETTINGS_ENV, group: SETTINGS_GROUP, description: 'appearance settings' },
    { key: 'settings_preferences', value: sections.preferences, env: SETTINGS_ENV, group: SETTINGS_GROUP, description: 'preference settings' },
  ]
}

export function readSettingsConfigValue(configs, key) {
  return configs.find((item) => item.key === key)?.value ?? null
}

export function getSettingsConfigOptions() {
  return { env: SETTINGS_ENV, group: SETTINGS_GROUP }
}
