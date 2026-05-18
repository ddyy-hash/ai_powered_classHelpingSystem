function toList(value) {
  return Array.isArray(value) ? value : []
}

function uniqueStrings(values) {
  const seen = new Set()
  const result = []
  for (const value of values) {
    const text = String(value || '').trim()
    if (!text || seen.has(text)) continue
    seen.add(text)
    result.push(text)
  }
  return result
}

export function normalizeWeakPointNames(items = []) {
  return uniqueStrings(
    toList(items)
      .map((item) => {
        if (item && typeof item === 'object') {
          return item.knowledge_point || item.name || item.knowledge_point_id || ''
        }
        return item
      }),
  )
}

export function normalizeWeakPointDetails(items = []) {
  return toList(items)
    .map((item) => {
      if (item && typeof item === 'object') {
        const knowledgePoint = item.knowledge_point || item.name || item.knowledge_point_id || ''
        if (!knowledgePoint) return null
        return {
          knowledgePoint,
          knowledgePointId: item.knowledge_point_id || null,
          issueCount: Number(item.issue_count || 0),
          currentMasteryPercent: item.current_mastery_percent ?? null,
          predictedMastery7d: item.predicted_mastery_7d ?? null,
          masteryGap: item.mastery_gap ?? null,
          masteryTrend: item.mastery_trend || null,
          latestSource: item.latest_source || '',
          evidenceSourceCount: Number(item.evidence_source_count || 0),
        }
      }

      const text = String(item || '').trim()
      return text
        ? {
            knowledgePoint: text,
            knowledgePointId: null,
            issueCount: 0,
            currentMasteryPercent: null,
            predictedMastery7d: null,
            masteryGap: null,
            masteryTrend: null,
            latestSource: '',
            evidenceSourceCount: 0,
          }
        : null
    })
    .filter(Boolean)
}

export function normalizeExercisePersonalization(data = null) {
  if (!data || typeof data !== 'object') {
    return {
      adaptiveDifficulty: null,
      historyTotal: 0,
      submittedTotal: 0,
      correctTotal: 0,
      accuracyRate: null,
      avgTargetMastery: null,
      masteredKps: [],
      weakPoints: [],
      weakPointDetails: [],
      targetMastery: [],
      studentDataConnected: false,
    }
  }

  return {
    adaptiveDifficulty: data.adaptive_difficulty ?? data.adaptiveDifficulty ?? null,
    historyTotal: Number(data.history_total ?? data.historyTotal ?? 0),
    submittedTotal: Number(data.submitted_total ?? data.submittedTotal ?? 0),
    correctTotal: Number(data.correct_total ?? data.correctTotal ?? 0),
    accuracyRate: data.accuracy_rate ?? data.accuracyRate ?? null,
    avgTargetMastery: data.avg_target_mastery ?? data.avgTargetMastery ?? null,
    masteredKps: toList(data.mastered_kps ?? data.masteredKps ?? []),
    weakPoints: normalizeWeakPointNames(data.weak_points ?? data.weakPoints ?? []),
    weakPointDetails: normalizeWeakPointDetails(data.weak_point_details ?? data.weakPointDetails ?? []),
    targetMastery: toList(data.target_mastery ?? data.targetMastery ?? []),
    studentDataConnected: Boolean(data.student_data_connected ?? data.studentDataConnected),
  }
}

export function buildRecommendationBlueprint(data = {}) {
  const recommendations = toList(data.recommendations)
  const detailSource = toList(data.weak_point_details).length
    ? toList(data.weak_point_details)
    : toList(data.weak_points)
  const weakPointDetails = normalizeWeakPointDetails(detailSource)
  const weakPoints = normalizeWeakPointNames(detailSource).length
    ? normalizeWeakPointNames(detailSource)
    : normalizeWeakPointNames(recommendations.map((item) => item?.knowledge_point))

  return {
    courseName: data.course_name || data.courseName || '面向对象程序设计（Java）',
    weakPoints,
    weakPointDetails,
    recommendations,
    personalization: normalizeExercisePersonalization(data.personalization),
  }
}
