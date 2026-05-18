import { summarizeDocuments, toList } from './viewModels.js'

const EMPTY_INSIGHTS = {
  priority_students: [],
  actions: [],
}

const EMPTY_STUDENT_SNAPSHOT = {
  mastery: null,
  weakPointCount: 0,
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

function isCorruptedDisplayText(value) {
  return typeof value === 'string' && (/\?{2,}/.test(value) || value.includes('\ufffd'))
}

function deriveDocumentFallbackTitle(value, fallbackId, index) {
  const source = `${value || ''} ${fallbackId || ''}`
  const suffixMatch = source.match(/-([a-z0-9]{6,}\.[a-z0-9]+)\b/i)
  if (suffixMatch) {
    return `知识文档-${suffixMatch[1]}`
  }

  return `知识文档 ${index + 1}`
}

function formatStudentLabel(student, studentId) {
  const candidate = typeof student === 'string' ? student.trim() : ''
  const fallbackId = typeof studentId === 'string' ? studentId.trim() : ''
  const value = candidate || fallbackId

  if (UUID_PATTERN.test(value)) {
    return `学生${value.slice(-4)}`
  }

  if (isCorruptedDisplayText(value) && fallbackId) {
    return `学生${fallbackId.slice(-4)}`
  }

  return value || '学生'
}

export function resolveDashboardStudentId(user) {
  const value = typeof user?.id === 'string' ? user.id.trim() : ''
  return value || null
}

export function buildDashboardDocuments(payload = {}) {
  const recent = summarizeDocuments(payload)
    .slice(0, 4)
    .map((doc, index) => ({
      ...doc,
      title: isCorruptedDisplayText(doc.title)
        ? deriveDocumentFallbackTitle(doc.title, doc.id, index)
        : doc.title,
    }))
  const explicitTotal = Number(payload?.file_total)
  const total = Number.isFinite(explicitTotal) ? explicitTotal : toList(payload).length

  return {
    total,
    recent,
  }
}

export function buildTeacherDashboardState(
  statsPayload = {},
  insightsPayload = EMPTY_INSIGHTS,
  trendsPayload = {}
) {
  const byLevel = statsPayload?.by_level || {}
  const activeWarnings = Number(statsPayload?.active_warnings)
  const warningCount = Number.isFinite(activeWarnings)
    ? activeWarnings
    : (byLevel.high || 0) + (byLevel.medium || 0)
  const normalizedInsights = {
    ...(insightsPayload || EMPTY_INSIGHTS),
    priority_students: toList(insightsPayload?.priority_students).map((item) => {
      const student = formatStudentLabel(item?.student, item?.student_id)
      const trigger = item?.trigger || '学习风险'
      const description = isCorruptedDisplayText(item?.description)
        ? `${student}近期在“${trigger}”相关内容上需要重点关注。`
        : item?.description

      return {
        ...item,
        student,
        description,
      }
    }),
  }

  return {
    warningCount,
    insights: normalizedInsights,
    trendCards: Array.isArray(trendsPayload?.trend_cards) ? trendsPayload.trend_cards : [],
    focusKnowledgePoints: toList(trendsPayload?.top_knowledge_points).map((item) => ({
      knowledgePoint: item?.knowledge_point || item?.knowledgePoint || '未命名知识点',
      count: Number(item?.count) || 0,
    })),
    topTrigger: trendsPayload?.top_trigger || '',
  }
}

export function buildStudentDashboardState(portraitPayload = {}, pathPayload = {}) {
  return {
    learningPath: Array.isArray(pathPayload?.graph_steps)
      ? pathPayload.graph_steps
      : Array.isArray(pathPayload?.steps)
      ? pathPayload.steps
      : [],
    snapshot: {
      mastery: portraitPayload?.mastery ?? EMPTY_STUDENT_SNAPSHOT.mastery,
      weakPointCount: Array.isArray(portraitPayload?.weak_points)
        ? portraitPayload.weak_points.length
        : EMPTY_STUDENT_SNAPSHOT.weakPointCount,
    },
  }
}
