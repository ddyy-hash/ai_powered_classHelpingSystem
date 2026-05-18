/**
 * 全景式学生能力画像 — 视图模型
 * 负责将 API 响应数据转换为各组件所需的展示格式
 */

const ABILITY_COLOR_KEYS = ['dim_1', 'dim_2', 'dim_3', 'dim_4', 'dim_5', 'dim_6']

// DyGKT 推断的 6 维能力体系
const DEFAULT_DIMENSIONS = [
  { key: 'concept',     name: '概念理解', score: 0, target: 90, color_key: 'dim_1' },
  { key: 'application', name: '应用分析', score: 0, target: 90, color_key: 'dim_2' },
  { key: 'analysis',    name: '综合评价', score: 0, target: 90, color_key: 'dim_3' },
  { key: 'memory',      name: '记忆回顾', score: 0, target: 90, color_key: 'dim_4' },
  { key: 'logic',       name: '逻辑推理', score: 0, target: 90, color_key: 'dim_5' },
  { key: 'innovation',  name: '实践创新', score: 0, target: 90, color_key: 'dim_6' },
]

/**
 * 规范化能力维度数组
 * score 字段可能是 0–1 浮点或 0–100 百分比，统一转换为 0–100 整数
 */
export function normalizeDimensions(rawDimensions) {
  if (!rawDimensions?.length) return DEFAULT_DIMENSIONS

  return rawDimensions.map((dim, i) => {
    const rawScore = Number(dim.score ?? 0)
    // 如果 score <= 1.0 且非零，视为 0–1 浮点，乘以 100
    const score = rawScore > 0 && rawScore <= 1.0 ? Math.round(rawScore * 100) : Math.round(rawScore)
    return {
      key: dim.key || `dim_${i + 1}`,
      name: dim.name || `维度${i + 1}`,
      score: Math.max(0, Math.min(100, score)),
      target: Number(dim.target ?? 90),
      trend: dim.trend || 'stable',
      color_key: dim.color_key || ABILITY_COLOR_KEYS[i % ABILITY_COLOR_KEYS.length],
    }
  })
}

/**
 * 规范化知识点掌握度列表
 * - score 统一为 0–1 浮点（组件内再 ×100 展示）
 * - 同时保留 current_mastery_percent（0–100 百分比）供新组件直接使用
 * - 按掌握度升序排列（薄弱在前）
 */
export function normalizeMasteryList(rawList) {
  if (!rawList?.length) return []

  return rawList
    .map(item => {
      // score 字段兼容 0–1 和 0–100
      const rawScore = Number(item.score ?? item.mastery_level ?? 0)
      const score = rawScore > 1.0 ? rawScore / 100 : rawScore
      const pct = Math.max(0, Math.min(100, score * 100))
      return {
        knowledge_point_id: item.knowledge_point_id,
        name: item.name || item.knowledge_point || '未命名知识点',
        score: Math.max(0, Math.min(1, score)),
        current_mastery_percent: pct,
        predicted_mastery_7d: item.predicted_mastery_7d ?? null,
        mastery_trend: item.mastery_trend || 'stable',
        trajectory_7d: Array.isArray(item.trajectory_7d) ? item.trajectory_7d : null,
        delta_7d: item.delta_7d ?? null,
        algorithm: item.algorithm ?? null,
        latest_source: item.latest_source || '',
        issue_count: item.issue_count || 0,
      }
    })
    .sort((a, b) => a.score - b.score)
}

/**
 * 规范化 AI 建议列表
 */
export function normalizeAiSuggestions(rawSuggestions) {
  if (!rawSuggestions?.length) return []

  return rawSuggestions.map((item, i) => {
    if (typeof item === 'string') return { index: i + 1, content: item, category: 'general' }
    return {
      index: item.index || i + 1,
      content: item.content || item.suggestion || '',
      category: item.category || 'general',
    }
  })
}

/**
 * 规范化周目标数据
 */
export function normalizeWeeklyGoal(raw) {
  if (!raw) return { total: 20, completed: 0, percentage: 0 }
  return {
    total: Number(raw.total ?? 20),
    completed: Number(raw.completed ?? 0),
    percentage: Number(raw.percentage ?? 0),
  }
}

/**
 * 规范化弱点列表（用于 WeakPointsCard）
 * - mastery_level / current_mastery_percent 统一处理
 * - priority 补全
 */
export function normalizeWeakPoints(rawList) {
  if (!rawList?.length) return []
  return rawList.slice(0, 10).map((item, i) => {
    const rawMastery = item.current_mastery_percent ?? (item.mastery_level != null ? item.mastery_level * 100 : null) ?? 40
    return {
      knowledge_point_id: item.knowledge_point_id,
      knowledge_point: item.knowledge_point || item.name || `知识点${i + 1}`,
      name: item.knowledge_point || item.name || `知识点${i + 1}`,
      current_mastery_percent: Math.max(0, Math.min(100, Number(rawMastery))),
      mastery_level: Math.max(0, Math.min(1, Number(rawMastery) / 100)),
      predicted_mastery_7d: item.predicted_mastery_7d ?? null,
      mastery_trend: item.mastery_trend || 'stable',
      trajectory_7d: Array.isArray(item.trajectory_7d) ? item.trajectory_7d : null,
      delta_7d: item.delta_7d ?? null,
      algorithm: item.algorithm ?? null,
      priority: item.priority ?? (i + 1),
      issue_count: item.issue_count ?? 0,
      latest_source: item.latest_source || '',
    }
  })
}

/**
 * 构建完整的全景画像视图数据（从 /panoramic 响应中提取）
 */
export function buildPanoramicViewModel(apiData) {
  if (!apiData) return null

  // score_trend: 后端最新在前，前端 sparkline 期望最旧在前
  const rawTrend = Array.isArray(apiData.score_trend) ? apiData.score_trend : []

  return {
    studentId: apiData.student_id,
    studentName: apiData.student_name,
    courseId: apiData.course_id,
    courseName: apiData.course_name,
    generatedAt: apiData.generated_at,

    overall: apiData.overall ?? null,
    algorithm: apiData.algorithm ?? apiData.overall?.algorithm ?? null,

    abilityDimensions: normalizeDimensions(apiData.ability_dimensions),

    // 保留原始字段名以兼容 PanoramicPortraitView 模板使用 data.xxx 访问
    ability_dimensions: normalizeDimensions(apiData.ability_dimensions),

    learningStats: apiData.learning_stats ?? null,
    learning_stats: apiData.learning_stats ?? null,

    knowledgeMastery: normalizeMasteryList(apiData.knowledge_mastery),
    knowledge_mastery: normalizeMasteryList(apiData.knowledge_mastery),

    weakPoints: normalizeWeakPoints(apiData.weak_points ?? []),
    weak_points: normalizeWeakPoints(apiData.weak_points ?? []),

    aiSuggestions: normalizeAiSuggestions(apiData.ai_suggestions),
    ai_suggestions: normalizeAiSuggestions(apiData.ai_suggestions),

    weeklyGoal: normalizeWeeklyGoal(apiData.weekly_goal),
    weekly_goal: normalizeWeeklyGoal(apiData.weekly_goal),

    scoreTrend: [...rawTrend].reverse(), // 修正为最旧在前

    // 后端明确告知是否有真实数据，null 表示未知（乐观展示）
    hasRealData: apiData.has_real_data ?? null,
    platformHints: apiData.platform_hints ?? null,
  }
}

/**
 * 从能力维度数组构建雷达图 indicators（当 radarData 接口不可用时的降级）
 */
export function buildRadarIndicators(dimensions) {
  const dims = normalizeDimensions(dimensions)
  return dims.map(d => ({ name: d.name, max: 100 }))
}

/**
 * 格式化统计数字显示
 */
export function formatStatValue(value, type = 'number') {
  if (value === null || value === undefined) return '--'
  if (type === 'percent') return `${Number(value).toFixed(1)}%`
  if (type === 'number') {
    const n = Number(value)
    if (n >= 10000) return `${(n / 10000).toFixed(1)}万`
    if (n >= 1000) return n.toLocaleString()
    return String(n)
  }
  return String(value)
}
