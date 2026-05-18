function toList(value) {
  if (Array.isArray(value)) return value
  if (Array.isArray(value?.items)) return value.items
  return []
}

function normalizeKey(value) {
  return String(value || '').trim().toLowerCase()
}

function toPercent(value, fallback = 0) {
  const parsed = Number(value)
  if (!Number.isFinite(parsed)) return fallback
  return Math.max(0, Math.min(100, Math.round(parsed)))
}

export function groupKnowledgePredictionHistory(items = []) {
  const grouped = {}
  for (const item of toList(items)) {
    const key = normalizeKey(item.knowledge_point_id || item.knowledge_point)
    if (!key) continue
    if (!grouped[key]) grouped[key] = []
    grouped[key].push({
      ...item,
      current_mastery_percent: toPercent(item.current_mastery_percent, 0),
    })
  }

  Object.values(grouped).forEach((list) => {
    list.sort((a, b) => String(a.created_at || '').localeCompare(String(b.created_at || '')))
  })

  return grouped
}

function riskTone(current, predicted) {
  if (current < 50 || predicted < 55) return 'danger'
  if (current < 70 || predicted < 72) return 'warning'
  return 'success'
}

export function buildKnowledgePredictionRows(predictions = [], historyItems = []) {
  const historyMap = Array.isArray(historyItems) ? groupKnowledgePredictionHistory(historyItems) : historyItems || {}

  return toList(predictions)
    .map((item, index) => {
      const key = normalizeKey(item.knowledge_point_id || item.knowledge_point)
      const history = toList(historyMap[key])
      const historySeries = history.map((entry) => toPercent(entry.current_mastery_percent, 0))
      const current = toPercent(item.current_mastery_percent, toPercent(item.mastery_level, 0))
      const predicted = item.predicted_mastery_7d == null ? null : toPercent(item.predicted_mastery_7d, current)
      const confidence = item.prediction_confidence == null ? null : Math.round(Number(item.prediction_confidence) * 100)

      return {
        id: item.knowledge_point_id || `prediction_${index}`,
        knowledgePoint: item.knowledge_point || item.knowledge_point_id || `知识点 ${index + 1}`,
        currentMastery: current,
        predictedMastery: predicted,
        confidence,
        trend: item.mastery_trend || 'stable',
        historySeries: historySeries.length ? historySeries : [current, current],
        tone: riskTone(current, predicted ?? current),
        sourceCount: item.evidence_source_count || item.total_responses || 0,
      }
    })
    .sort((a, b) => a.currentMastery - b.currentMastery)
}
