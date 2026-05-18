function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

export const DINGTALK_EVENT_OPTIONS = [
  {
    value: 'warning_summary',
    label: '自动推送预警摘要',
    description: '预警分析完成后自动通知',
  },
  {
    value: 'homework_review_completed',
    label: '自动推送批改完成',
    description: 'AI 批改完成后自动通知',
  },
]

export const DINGTALK_MODE_OPTIONS = [
  { value: 'robot', label: '群机器人' },
  { value: 'app', label: '企业应用 V2' },
]

export const DINGTALK_TEMPLATE_META = [
  {
    key: 'test_message',
    label: '测试消息',
    description: '点击“发送测试消息”时使用。',
  },
  {
    key: 'sync_summary',
    label: '同步摘要',
    description: '点击“立即同步”时使用。',
  },
  {
    key: 'warning_summary',
    label: '预警摘要',
    description: '自动推送学习预警时使用。',
  },
  {
    key: 'homework_review_completed',
    label: '批改完成',
    description: '作业批改完成时使用。',
  },
  {
    key: 'teacher_review_report',
    label: '老师学情报告',
    description: '老师在平台复核后手动推送学情报告到钉钉群时使用。',
  },
]

export const DINGTALK_DEFAULT_TEMPLATES = {
  test_message: {
    title: '教学闭环能力确认',
    text: [
      '平台已完成钉钉联调。',
      '1. 作业支持自动检测、自动批改与评分回传。',
      '2. 批改结果会同步到平台老师可查看的学生学情界面。',
      '3. 老师可先在平台复核，再决定是否将学情报告推送到钉钉群。',
      '4. 当前确认消息由 {{ app_name }} 发送，用于校验通知链路可用。',
    ].join('\n'),
  },
  sync_summary: {
    title: '教学数据同步摘要',
    text: [
      '本次已完成教学数据同步。',
      '作业总数：{{ homework_total }}',
      '活动预警：{{ warning_total }}',
      '知识片段：{{ rag_total }}',
      '同步时间：{{ synced_at }}',
      '如需对学生学情进行群内通报，请先由老师在平台完成复核。',
    ].join('\n'),
  },
  warning_summary: {
    title: '学生学习预警摘要',
    text: [
      '学生：{{ student }}',
      '风险等级：{{ level }}',
      '触发项：{{ trigger }}',
      '说明：{{ description }}',
      '建议老师先在平台学情界面查看详情，再决定是否推送至钉钉群。',
    ].join('\n'),
  },
  homework_review_completed: {
    title: '作业批改与学情反馈完成',
    text: [
      '学生 ID：{{ student_id }}',
      '文件：{{ original_filename }}',
      '得分：{{ score }}/{{ total_score }}',
      '状态：{{ status }}',
      '反馈摘要：{{ summary }}',
      '系统已将结果同步到老师学情界面，老师可复核后决定是否推送到钉钉群。',
    ].join('\n'),
  },
  teacher_review_report: {
    title: '老师复核后学情报告',
    text: [
      '学生：{{ student_name }}',
      '得分：{{ score_text }}',
      '风险等级：{{ risk }}',
      '批改摘要：{{ summary }}',
      '薄弱点：{{ weak_points }}',
      '老师建议：{{ teacher_actions }}',
      '推荐练习数：{{ recommended_exercise_count }}',
      '说明：{{ push_guidance }}',
    ].join('\n'),
  },
}

export const DINGTALK_DEFAULT_RETRY_POLICY = {
  max_attempts: 3,
  base_delay_seconds: 1,
}

function normalizeRetryPolicy(value = {}) {
  const maxAttempts = Number.parseInt(value?.max_attempts, 10)
  const baseDelaySeconds = Number.parseFloat(value?.base_delay_seconds)

  return {
    max_attempts: Number.isFinite(maxAttempts) && maxAttempts > 0
      ? maxAttempts
      : DINGTALK_DEFAULT_RETRY_POLICY.max_attempts,
    base_delay_seconds: Number.isFinite(baseDelaySeconds) && baseDelaySeconds >= 0
      ? baseDelaySeconds
      : DINGTALK_DEFAULT_RETRY_POLICY.base_delay_seconds,
  }
}

function normalizeTemplates(value = {}) {
  const normalized = clone(DINGTALK_DEFAULT_TEMPLATES)

  Object.entries(value || {}).forEach(([key, template]) => {
    if (!template || typeof template !== 'object') return
    normalized[key] = {
      title: String(template.title ?? normalized[key]?.title ?? ''),
      text: String(template.text ?? normalized[key]?.text ?? ''),
    }
  })

  return normalized
}

function normalizeEventList(value, fallback) {
  if (!Array.isArray(value)) return [...fallback]

  const normalized = value
    .map((item) => String(item || '').trim())
    .filter(Boolean)

  return normalized.length ? [...new Set(normalized)] : [...fallback]
}

export function createPlatformForm(platformId = '') {
  const isDingtalk = platformId === 'dingtalk'
  const isMooc = platformId === 'mooc'
  const isChaoxing = platformId === 'chaoxing'

  return {
    mode: isDingtalk ? 'robot' : (isMooc || isChaoxing) ? 'scrape' : 'standard',
    api_key: '',
    api_secret: '',
    username: '',
    password: '',
    base_url: '',
    school_id: '',
    school_name: '',
    school_role: isMooc || isChaoxing ? 'teacher' : '',
    notify_url: '',
    error_url: '',
    return_url: '',
    webhook_url: '',
    sign_secret: '',
    keyword: '',
    notification_events: isDingtalk
      ? DINGTALK_EVENT_OPTIONS.map((item) => item.value)
      : [],
    retry_policy: { ...DINGTALK_DEFAULT_RETRY_POLICY },
    message_templates: clone(DINGTALK_DEFAULT_TEMPLATES),
    app_key: '',
    app_secret: '',
    corp_id: '',
    agent_id: '',
    callback_url: '',
    event_token: '',
    aes_key: '',
    enabled: true,
  }
}

export function normalizePlatformConfig(platformId = '', payload = {}) {
  const base = createPlatformForm(platformId)
  const isDingtalk = platformId === 'dingtalk'

  return {
    ...base,
    ...payload,
    mode: String(payload?.mode || base.mode),
    base_url: payload?.base_url || base.base_url,
    school_id: payload?.school_id || base.school_id,
    school_name: payload?.school_name || base.school_name,
    school_role: payload?.school_role || base.school_role,
    notify_url: payload?.notify_url || base.notify_url,
    error_url: payload?.error_url || base.error_url,
    return_url: payload?.return_url || base.return_url,
    notification_events: isDingtalk
      ? normalizeEventList(payload?.notification_events, base.notification_events)
      : [],
    retry_policy: isDingtalk
      ? normalizeRetryPolicy(payload?.retry_policy)
      : { ...base.retry_policy },
    message_templates: isDingtalk
      ? normalizeTemplates(payload?.message_templates)
      : clone(base.message_templates),
    enabled: payload?.enabled !== false,
  }
}

export function buildPlatformConfigPayload(platformId = '', form = {}) {
  return normalizePlatformConfig(platformId, form)
}
