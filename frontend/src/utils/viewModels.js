import { normalizeHomeworkReviewResult } from './homeworkReview.js'

/**
 * 将后端 UTC 时间字符串转为本地时间显示（如 "2026-04-16 14:30:25"）
 * 后端存的是 UTC，直接显示会差 +8 小时，这里做转换。
 */
function formatLocalTime(raw) {
  if (!raw) return '刚刚'
  // 如果已经是格式化好的中文字符串，直接返回
  if (typeof raw === 'string' && /[\u4e00-\u9fa5]/.test(raw)) return raw
  // 后端存的是 UTC，字符串没有时区标识（无 Z / 无 +xx:xx）
  // new Date("2026-04-15 23:17:11") 会被浏览器当成本地时间，不会 +8
  // 需要把空格换成 T 并补 Z，强制当 UTC 解析
  let dateStr = raw
  if (typeof raw === 'string' && !raw.endsWith('Z') && !/[+\-]\d{2}:\d{2}$/.test(raw)) {
    dateStr = raw.trim().replace(' ', 'T') + 'Z'
  }
  const d = new Date(dateStr)
  if (isNaN(d.getTime())) return raw
  // 用浏览器本地时区格式化（中国用户自动显示 UTC+8）
  return d.toLocaleString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
    hour12: false,
  }).replace(/\//g, '-')
}

export { formatLocalTime }

export function toList(payload) {
  if (Array.isArray(payload)) return payload
  if (Array.isArray(payload?.items)) return payload.items
  if (Array.isArray(payload?.data)) return payload.data
  return []
}

export function summarizeDocuments(items = []) {
  const list = toList(items)
  return list.map((doc, index) => {
    const metadata = doc.metadata || doc.doc_metadata || {}
    const chunkIndex = metadata.chunk_index ?? doc.chunk_index
    const chunks =
      metadata.chunk_count ??
      doc.doc_count ??
      doc.chunk_count ??
      (Number.isFinite(chunkIndex) ? chunkIndex + 1 : 0)

    return {
      id: doc.doc_id || doc.id || `doc_${index}`,
      title: metadata.filename || doc.filename || `知识文档 ${index + 1}`,
      course: doc.course || doc.course_id || metadata.course_id || '知识库',
      chunks,
      status: doc.status || (chunks > 0 ? '已索引' : '待处理'),
      updatedAt: doc.updated_at || doc.created_at || '刚刚',
    }
  })
}

export function summarizeKnowledgePoints(items = []) {
  return toList(items).map((item, index) => ({
    id: item.id || item.point_id || `kp_${index}`,
    name: item.name || item.title || `知识点 ${index + 1}`,
    description: item.description || item.summary || '暂无说明',
    mastery: item.mastery ?? 0,
    course: item.course_name || item.course_id || '通用课程',
  }))
}

export function summarizeGraphs(graphs = [], nodes = [], edges = []) {
  const graphList = toList(graphs)
  const nodeList = toList(nodes)
  const edgeList = toList(edges)
  const domains = ['Python', 'Java', '算法', '数据结构', 'Web']

  return {
    totalGraphs: graphList.length,
    totalNodes: nodeList.length,
    totalEdges: edgeList.length,
    domains: domains.map((name, index) => ({
      name,
      count: Math.max(1, Math.floor(nodeList.length / domains.length) + (index % 2)),
    })),
  }
}

export function summarizeHomework(items = []) {
  return toList(items).map((item, index) => {
    const raw = item.status || 'pending'
    const uiStatus = raw === 'reviewed' ? 'reviewed' : 'pending'
    return {
      id: item.homework_id || item.id || `hw_${index}`,
      filename: item.filename || item.title || item.name || `作业_${index + 1}.pdf`,
      mimeType: item.mime_type || item.mimeType || '',
      uploader: item.student_id || item.uploader || item.user_name || item.student_name || item.created_by || '未知用户',
      course: item.course || item.course_name || '知识库课程',
      uploadTime: formatLocalTime(item.upload_time || item.created_at),
      status: uiStatus,
      score: item.score ?? null,
      aiCommentCount: item.ai_comment_count ?? 0,
      isGenerated: item.isGenerated || false,
      hasReview: item.hasReview || item.ai_comment_count > 0 || false,
      generatedFileUrl: item.generatedFileUrl || item.file_url || null,
      generatedHomeworkId: item.generatedHomeworkId || item.homework_id || null,
    }
  })
}

export function summarizeEvaluation(summary = {}, history = {}) {
  const summaryData = summary || {}
  // history 可能是 { items: [...], total, page } 形式（后端分页响应），也可能直接是数组
  const historyRaw = history || {}
  const historyItems = Array.isArray(historyRaw)
    ? historyRaw
    : toList(historyRaw.items ?? historyRaw)
  return {
    mastery: summaryData.mastery ?? 0,
    progress: summaryData.progress ?? 0,
    grade: summaryData.grade || '--',
    trend: summaryData.trend || 'stable',
    change: summaryData.change || '0',
    // 后端明确告知是否有真实数据（mastery_records 或 evaluation_history 非空）
    hasRealData: summaryData.has_real_data ?? null,
    totalKnowledgePoints: summaryData.total_knowledge_points ?? 0,
    history: historyItems.map((item, index) => ({
      id: item.id || `eh_${index}`,
      title: item.type || item.title || '阶段评估',
      date: item.date || item.created_at || '本周',
      score: typeof item.score === 'number' ? `${item.score} 分` : item.score || '--',
    })),
  }
}

export function summarizeWarnings(items = [], stats = {}) {
  const list = toList(items).map((item, index) => ({
    id: item.id || `warn_${index}`,
    studentId: item.student_id || item.user_id || `student_${index}`,
    student: item.student || item.student_name || `学生 ${index + 1}`,
    course: item.course || item.course_name || '程序设计基础',
    level: item.level || 'medium',
    levelText: item.levelText || levelText(item.level || 'medium'),
    description: item.description || item.reason || '近期学习行为和成绩波动出现异常。',
    trigger: item.trigger || '成绩波动',
    date: item.date || item.created_at || '今日',
    status: item.status || 'active',
    evidence: toList(item.evidence),
    suggestions: toList(item.suggestions),
    riskFactors: toList(item.risk_factors),
    recommendedActions: toList(item.recommended_actions),
  }))

  const byLevel = stats.by_level || {}
  const resolved = stats.resolved ?? stats.resolved_warnings
  const high = stats.high ?? byLevel.high
  const medium = stats.medium ?? byLevel.medium
  const low = stats.low ?? byLevel.low

  return {
    list,
    stats: [
      { title: '高风险', value: high ?? list.filter((item) => item.level === 'high').length, tone: 'danger' },
      { title: '中风险', value: medium ?? list.filter((item) => item.level === 'medium').length, tone: 'warning' },
      { title: '低风险', value: low ?? list.filter((item) => item.level === 'low').length, tone: 'info' },
      { title: '已处理', value: resolved ?? list.filter((item) => item.status === 'resolved').length, tone: 'success' },
    ],
  }
}

export function summarizePortrait(payload = {}, extras = {}) {
  const data = payload || {}
  const analyticsRaw = data.analytics || {}
  const predictionRaw = data.prediction || analyticsRaw.prediction || {}
  const platformLinksRaw = data.platform_links || analyticsRaw.platform_links || {}
  const strengthsRaw = toList(extras.strengths?.strengths || extras.strengths)
  const weaknessesRaw = toList(extras.weaknesses?.weaknesses || extras.weaknesses)
  const weakPoints = toList(data.weak_points)
  const knowledgePointPredictions = toList(data.knowledge_point_predictions || data.weak_points)
  const recommendedExercises = toList(extras.recommendations?.recommendations || extras.recommendations)
  const nextActions = toList(data.next_actions || extras.progress?.next_actions)
  const recommendedActions = toList(data.recommended_actions || data.next_actions)
  const graphPath = toList(extras.path?.graph_steps || extras.path?.steps)
  const progressList = toList(extras.progress).length
    ? toList(extras.progress)
    : [
        analyticsRaw.review_count !== undefined
          ? { label: '作业批改记录', value: `${analyticsRaw.review_count}` }
          : null,
        analyticsRaw.evaluation_count !== undefined
          ? { label: '评估记录', value: `${analyticsRaw.evaluation_count}` }
          : null,
        analyticsRaw.warning_count !== undefined
          ? { label: '预警记录', value: `${analyticsRaw.warning_count}` }
          : null,
        platformLinksRaw.mooc_course_count
          ? { label: 'MOOC 同步课程', value: `${platformLinksRaw.mooc_course_count} 门` }
          : null,
      ].filter(Boolean)

  return {
    name: data.name || data.username || '学习者',
    roleTitle: data.role_title || '跨课程学习者',
    mastery: data.mastery ?? 0,
    focus: data.focus ?? 0,
    completion: data.completion ?? 0,
    risk: data.risk ?? '未评估',
    riskScore: data.risk_score ?? 0,
    masteryState: data.mastery_state || 'unknown',
    forgettingFactor: data.forgetting_factor ?? 0,
    evidenceSupport: data.evidence_support ?? 0,
    strengths: strengthsRaw.length
      ? strengthsRaw.map((item) => typeof item === 'string' ? item : (item.knowledge_point || item.label || item.name))
      : [],
    weaknesses: weakPoints.length
      ? weakPoints.map((item) => item.knowledge_point || item.name || '待提升点')
      : weaknessesRaw.length
      ? weaknessesRaw.map((item) => typeof item === 'string' ? item : (item.knowledge_point || item.label || item.name))
      : [],
    progress: progressList,
    knowledgePointPredictions,
    weakPoints,
    evidence: toList(data.evidence),
    riskFactors: toList(data.risk_factors),
    recommendedExercises,
    nextActions,
    recommendedActions,
    graphPath,
    analytics: {
      reviewCount: analyticsRaw.review_count || 0,
      evaluationCount: analyticsRaw.evaluation_count || 0,
      warningCount: analyticsRaw.warning_count || 0,
      weakPointCount: analyticsRaw.weak_point_count || weakPoints.length,
      recommendedExerciseCount: analyticsRaw.recommended_exercise_count || recommendedExercises.length,
      evidenceCount: analyticsRaw.evidence_count || toList(data.evidence).length,
      latestScore: analyticsRaw.latest_score ?? null,
      averageScore: analyticsRaw.average_score ?? null,
      scoreDelta: analyticsRaw.score_delta ?? 0,
      trendDirection: analyticsRaw.trend_direction || 'stable',
      scoreTrend: toList(analyticsRaw.score_trend),
    },
    prediction: {
      predictedMastery7d: predictionRaw.predicted_mastery_7d ?? null,
      predictedCompletion7d: predictionRaw.predicted_completion_7d ?? null,
      predictedRiskScore7d: predictionRaw.predicted_risk_score_7d ?? null,
      predictedRiskLevel7d: predictionRaw.predicted_risk_level_7d || '',
      confidence: predictionRaw.confidence ?? null,
      interventionUrgency: predictionRaw.intervention_urgency || '',
      narrative: predictionRaw.narrative || '',
    },
    platformLinks: {
      hasHomeworkReview: Boolean(platformLinksRaw.has_homework_review),
      hasWarningHistory: Boolean(platformLinksRaw.has_warning_history),
      hasMoocSync: Boolean(platformLinksRaw.has_mooc_sync),
      moocCourseCount: platformLinksRaw.mooc_course_count || 0,
      moocAverageProgress: platformLinksRaw.mooc_average_progress ?? 0,
      moocAverageScore: platformLinksRaw.mooc_average_score ?? 0,
      moocSyncedLoginId: platformLinksRaw.mooc_synced_login_id || '',
      teacherReportReady: Boolean(platformLinksRaw.teacher_report_ready),
      teacherReportPushed: Boolean(platformLinksRaw.teacher_report_pushed),
      teacherReportLastPushAt: platformLinksRaw.teacher_report_last_push_at || '',
    },
    latestReview: data.latest_review ? normalizeHomeworkReviewResult(data.latest_review) : null,
    teacherReport: data.teacher_report ? {
      reviewId: data.teacher_report.review_id || '',
      title: data.teacher_report.title || '老师复核后学情报告',
      studentName: data.teacher_report.student_name || data.name || '学生',
      scoreText: data.teacher_report.score_text || '--/--',
      risk: data.teacher_report.risk || data.risk || '中风险',
      summary: data.teacher_report.summary || '',
      weakPoints: Array.isArray(data.teacher_report.weak_points) ? data.teacher_report.weak_points : [],
      teacherActions: Array.isArray(data.teacher_report.teacher_actions) ? data.teacher_report.teacher_actions : [],
      recommendedExerciseCount: data.teacher_report.recommended_exercise_count || 0,
      pushGuidance: data.teacher_report.push_guidance || '',
      lastPush: data.teacher_report.last_push || null,
    } : null,
  }
}

export function summarizeSettings(user) {
  return {
    username: user?.username || '未命名用户',
    email: user?.email || '未绑定',
    phone: user?.phone || '未绑定',
    role: user?.role || 'student',
  }
}

function levelText(level) {
  if (level === 'high') return '高风险'
  if (level === 'low') return '低风险'
  return '中风险'
}
