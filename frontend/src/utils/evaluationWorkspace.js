function toList(value) {
  if (Array.isArray(value)) return value
  if (Array.isArray(value?.items)) return value.items
  return []
}

function normalizeKey(value) {
  return String(value || '').trim().toLowerCase()
}

function parsePercent(value, fallback = 0) {
  if (typeof value === 'number' && Number.isFinite(value)) return Math.round(value)
  const text = String(value ?? '').replace('%', '').replace('分', '').trim()
  if (!text) return fallback
  const parsed = Number(text)
  return Number.isFinite(parsed) ? Math.round(parsed) : fallback
}

function clampPercent(value) {
  return Math.max(0, Math.min(100, Math.round(value)))
}

function parseHistoryTimestamp(value) {
  const raw = String(value || '').trim()
  if (!raw) return Number.NaN
  const normalized = /^\d{4}-\d{2}-\d{2}$/.test(raw) ? `${raw}T00:00:00` : raw
  const timestamp = new Date(normalized).getTime()
  return Number.isFinite(timestamp) ? timestamp : Number.NaN
}

export function buildHistoryTrendSeries(items = [], fallback = 0, maxPoints = 6) {
  const records = toList(items)
    .map((item, index) => ({
      index,
      score: parsePercent(item?.score, Number.NaN),
      timestamp: parseHistoryTimestamp(item?.date || item?.created_at),
    }))
    .filter((item) => Number.isFinite(item.score))

  if (records.length) {
    records.sort((left, right) => {
      const leftHasTime = Number.isFinite(left.timestamp)
      const rightHasTime = Number.isFinite(right.timestamp)
      if (leftHasTime && rightHasTime && left.timestamp !== right.timestamp) {
        return left.timestamp - right.timestamp
      }
      if (leftHasTime !== rightHasTime) {
        return leftHasTime ? -1 : 1
      }
      return left.index - right.index
    })
    return records.slice(-maxPoints).map((item) => item.score)
  }

  const safeFallback = Math.max(0, Math.min(100, Math.round(fallback || 0)))
  return [safeFallback, safeFallback]
}

function gradeFromProgress(progress) {
  if (progress >= 90) return 'A+'
  if (progress >= 80) return 'A'
  if (progress >= 70) return 'B+'
  if (progress >= 60) return 'B'
  return 'C'
}

function toneFromProgress(progress) {
  if (progress >= 80) return 'tone-success'
  if (progress >= 65) return 'tone-warning'
  return 'tone-info'
}

function normalizeName(item) {
  return String(item?.knowledge_point || item?.name || item?.knowledge_point_id || '').trim()
}

function includesName(text, name) {
  const source = String(text || '').toLowerCase()
  const keyword = String(name || '').toLowerCase()
  return Boolean(source && keyword && source.includes(keyword))
}

function uniqueStrings(items = []) {
  return [...new Set(
    items
      .map((item) => String(item || '').trim())
      .filter(Boolean),
  )]
}

function progressFromWeakPoint(item, fallback = 0) {
  if (typeof item?.mastery_level === 'number' && Number.isFinite(item.mastery_level)) {
    return clampPercent(item.mastery_level * 100)
  }
  if (typeof item?.mastery_gap === 'number' && Number.isFinite(item.mastery_gap)) {
    return clampPercent((1 - item.mastery_gap) * 100)
  }
  if (item?.priority || item?.issue_count) {
    return clampPercent(92 - Number(item.priority || item.issue_count || 0) * 8)
  }
  return clampPercent(fallback)
}

function matchRecommendations(recommendations, name) {
  return recommendations.filter((item) => includesName(item?.knowledge_point, name))
}

function matchLearningPath(learningPath, name) {
  return learningPath.filter((item) =>
    includesName(item?.title, name) ||
    includesName(item?.description, name) ||
    toList(item?.path_reasoning).some((reason) => includesName(reason, name)),
  )
}

export function groupMasteryHistoryByPoint(items = []) {
  const grouped = {}
  for (const item of toList(items)) {
    const key = normalizeKey(item?.knowledge_point_id || item?.knowledge_point)
    if (!key) continue
    if (!grouped[key]) grouped[key] = []
    grouped[key].push(item)
  }

  Object.values(grouped).forEach((list) => {
    list.sort((a, b) => String(a.created_at || '').localeCompare(String(b.created_at || '')))
  })

  return grouped
}

function findPrediction(predictions, item, name) {
  const itemKey = normalizeKey(item?.knowledge_point_id || item?.knowledge_point || item?.name)
  const nameKey = normalizeKey(name)
  return toList(predictions).find((candidate) => {
    const candidateKey = normalizeKey(candidate?.knowledge_point_id || candidate?.knowledge_point || candidate?.name)
    return candidateKey && (candidateKey === itemKey || candidateKey === nameKey)
  }) || null
}

export function buildEvaluationCourseCards({
  evaluation = {},
  weakPoints = [],
  recommendations = [],
  learningPath = [],
  knowledgePointPredictions = [],
  masteryHistory = {},
} = {}) {
  const history = toList(evaluation.history)
  const baseProgress = parsePercent(evaluation.mastery || evaluation.progress, 0)
  const sourceItems = toList(weakPoints).length ? toList(weakPoints) : toList(knowledgePointPredictions)
  const cards = sourceItems
    .map((item, index) => {
      const name = normalizeName(item)
      if (!name) return null

      const prediction = findPrediction(knowledgePointPredictions, item, name)
      const progress = prediction?.current_mastery_percent ?? progressFromWeakPoint(item, baseProgress)
      const relatedRecommendations = matchRecommendations(toList(recommendations), name)
      const relatedPath = matchLearningPath(toList(learningPath), name)
      const topics = uniqueStrings([
        name,
        ...toList(item?.suggestions),
        ...relatedRecommendations.map((recommendation) => recommendation.knowledge_point),
      ]).slice(0, 8)
      const historyKey = normalizeKey(item?.knowledge_point_id || prediction?.knowledge_point_id || name)
      const predictionHistory = toList(masteryHistory[historyKey])
      const masteryHistorySeries = predictionHistory.map((entry) => parsePercent(entry.current_mastery_percent, progress))

      return {
        id: item.id || item.knowledge_point_id || `evaluation_card_${index}`,
        knowledgePointId: item.knowledge_point_id || prediction?.knowledge_point_id || '',
        name,
        grade: gradeFromProgress(progress),
        progress,
        tone: toneFromProgress(progress),
        summary: item.latest_source || item.reason || '来自最近一次真实学习诊断。',
        predictedMastery7d: prediction?.predicted_mastery_7d ?? null,
        predictionConfidence: prediction?.prediction_confidence ?? null,
        masteryTrend: prediction?.mastery_trend || 'stable',
        trajectory7d: Array.isArray(prediction?.trajectory_7d) ? prediction.trajectory_7d : null,
        delta7d: prediction?.delta_7d ?? null,
        algorithm: prediction?.algorithm ?? null,
        currentMasteryPercent: prediction?.current_mastery_percent ?? progress,
        topics,
        weakTopics: [name],
        history,
        recommendations: relatedRecommendations,
        path: relatedPath.length ? relatedPath : toList(learningPath),
        weakPoints: [item],
        masteryHistory: masteryHistorySeries,
        progressHistory: masteryHistorySeries,
        predictionHistory,
      }
    })
    .filter(Boolean)

  if (cards.length) {
    return cards
  }

  const hasRealData = Boolean(
    baseProgress > 0 ||
    history.length ||
    toList(recommendations).length ||
    toList(learningPath).length,
  )

  if (!hasRealData) {
    return []
  }

  const aggregateProgress = clampPercent(baseProgress || parsePercent(history[0]?.score, 0))
  const aggregateTopics = uniqueStrings([
    ...toList(recommendations).map((item) => item.knowledge_point),
    ...toList(learningPath).map((item) => item.title),
  ]).slice(0, 8)

  return [
    {
      id: 'evaluation_overview',
      knowledgePointId: '',
      name: '综合评估',
      grade: evaluation.grade || gradeFromProgress(aggregateProgress),
      progress: aggregateProgress,
      tone: toneFromProgress(aggregateProgress),
      summary: history[0]?.title
        ? `最近一次评估为“${history[0].title}”，当前页面展示的都是实时汇总结果。`
        : '当前页面展示的都是实时汇总结果。',
      topics: aggregateTopics,
      weakTopics: toList(weakPoints).map((item) => normalizeName(item)).filter(Boolean),
      history,
      recommendations: toList(recommendations),
      path: toList(learningPath),
      weakPoints: toList(weakPoints),
      predictedMastery7d: null,
      predictionConfidence: null,
      masteryTrend: 'stable',
      trajectory7d: null,
      delta7d: null,
      algorithm: null,
      currentMasteryPercent: aggregateProgress,
      masteryHistory: buildHistoryTrendSeries(history, aggregateProgress),
      progressHistory: buildHistoryTrendSeries(history, aggregateProgress),
      predictionHistory: [],
    },
  ]
}
