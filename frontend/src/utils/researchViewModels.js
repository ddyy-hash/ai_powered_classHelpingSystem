export function normalizeResearchSources(payload = {}) {
  const route = payload.research_route || payload.researchRoute
  const stack = payload.research_stack || payload.researchStack || {}
  const retrievalStack = Array.isArray(payload.retrieval_stack) ? payload.retrieval_stack : []
  const sources = Array.isArray(payload.sources) ? payload.sources : []

  const normalized = []

  if (route) {
    normalized.push({
      title: `Research Route: ${route}`,
      summary: [
        stack.embedding_model ? `Embedding: ${stack.embedding_model}` : null,
        stack.precise_retriever_model ? `Precise: ${stack.precise_retriever_model}` : null,
        stack.global_retrieval_engine ? `Global: ${stack.global_retrieval_engine}` : null,
      ].filter(Boolean).join(' | ') || 'Research retrieval is active for this answer.',
    })
  }

  if (retrievalStack.length) {
    normalized.push({
      title: 'Retrieval Stack',
      summary: retrievalStack.join(' -> '),
    })
  }

  if (payload.graph_fallback || payload.vision_fallback) {
    normalized.push({
      title: 'Fallback Flags',
      summary: [
        payload.graph_fallback ? 'GraphRAG fallback' : null,
        payload.vision_fallback ? 'Vision fallback' : null,
      ].filter(Boolean).join(' | '),
    })
  }

  for (const source of sources) {
    normalized.push({
      title: source.title || 'Matched Source',
      summary: source.summary || 'No summary available.',
    })
  }

  return normalized.length
    ? normalized
    : [{
        title: 'Sources will appear here',
        summary: 'Matched documents, retrieval paths, and runtime fallbacks are shown with the answer.',
      }]
}


export function normalizeAnnotationObjects(items = []) {
  if (!Array.isArray(items)) return []

  return items.map((item, index) => ({
    id: item.annotation_id || `annotation-${index + 1}`,
    questionNumber: item.question_number,
    questionId: item.question_id || item.question_number || null,
    body: item.body || 'Please inspect this annotated region.',
    severity: item.severity || 'medium',
    issueType: item.issue_type || 'review_issue',
    confidence: Number(item.confidence || 0),
    evidenceText: item.evidence_text || '',
    anchorBBox: Array.isArray(item.anchor_bbox) ? item.anchor_bbox : [],
    evidenceBBox: Array.isArray(item.evidence_bbox) ? item.evidence_bbox : [],
    page: Number(item.page || 0),
  }))
}
