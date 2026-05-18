import { normalizeAnnotationObjects } from './researchViewModels.js'

function inferArtifactType(raw = {}) {
  if (raw.artifact_type) {
    return raw.artifact_type
  }

  const candidate = `${raw.preview_url || ''} ${raw.graded_file_url || ''} ${raw.graded_filename || ''}`.toLowerCase()
  if (/\.(png|jpe?g|webp|gif|bmp)/.test(candidate) || raw.graded_image === true) {
    return 'image'
  }
  return 'document'
}

function normalizeIssue(issue = {}, index = 0) {
  return {
    // 始终带上 index 后缀，防止多条 title 相同的 issue 产生重复 key 导致 v-for 渲染异常
    id: issue.id || `${issue.title || issue.type || 'issue'}-${index}`,
    title: issue.title || issue.description || issue.type || `问题 ${index + 1}`,
    location: issue.location || (issue.question_number != null ? `第 ${issue.question_number} 题` : '待定位'),
    type: issue.type || 'review',
    reason: issue.reason || issue.message || issue.description || '需要进一步检查这一处内容。',
    suggestion: issue.suggestion || '根据批改提示修改后再重新检查一次。',
    severity: issue.severity || 'medium',
  }
}

export function normalizeHomeworkReviewResult(raw) {
  if (!raw) {
    return null
  }

  const artifactType = inferArtifactType(raw)
  const issues = Array.isArray(raw.issues) ? raw.issues.map(normalizeIssue) : []
  // review_details.graded_image 是布尔值，不能用作图片 URL；仅在 preview_url 缺失时
  // 才回退到 graded_file_url（仅对图片类型作业有意义）
  const previewUrl =
    raw.preview_url ||
    (artifactType === 'image' ? raw.graded_file_url || '' : '')

  const nextActions = Array.isArray(raw.next_actions) && raw.next_actions.length
    ? raw.next_actions
    : artifactType === 'image'
      ? ['先查看批改图片中的错题标记。', '根据错因说明修正答案后再重新练习相似题目。']
      : ['先下载带批注结果，对照问题位置逐条修改。', '修改完成后再重新提交或继续练习同类题目。']
  const evidenceChain = Array.isArray(raw.evidence_chain) ? raw.evidence_chain : []
  const knowledgeTags = Array.isArray(raw.knowledge_tags) ? raw.knowledge_tags : []
  const teacherActions = Array.isArray(raw.teacher_actions) ? raw.teacher_actions : []
  // 置信度：仅在字段存在且为有效数字时赋值，否则保留 null
  // 前端 formatConfidence(null) → 'N/A'；formatConfidence(0) → '0%'（极低但有效）
  const rawGradingConf = raw.grading_confidence ?? raw.confidence ?? null
  const rawAnchorConf  = raw.anchor_confidence ?? null
  const gradingConfidence = rawGradingConf != null && !Number.isNaN(Number(rawGradingConf))
    ? Number(rawGradingConf)
    : null
  const anchorConfidence = rawAnchorConf != null && !Number.isNaN(Number(rawAnchorConf))
    ? Number(rawAnchorConf)
    : null

  const hasScore = raw.score != null   // null/undefined 均视为未评分
  const scoreValue = hasScore ? Number(raw.score) : null
  const totalScore = Number(raw.total_score ?? 100)

  return {
    reviewId: raw.review_id || '',
    scoreValue,
    totalScore,
    // score 为 null 时显示"未评分"，防止 Number(null)=0 误导学生以为得了0分
    scoreText: hasScore ? `${scoreValue}/${totalScore}` : `未评分/${totalScore}`,
    summaryText: raw.summary || raw.review_details?.summary || '系统正在整理本次批改结果。',
    issueCount: issues.length,  // 以规范化后实际展示的数量为准，与清单条目保持一致
    issues,
    artifactType,
    artifactUrl: raw.graded_file_url || '',
    previewUrl,
    gradedFilename: raw.graded_filename || '',
    nextActions,
    hasArtifact: Boolean(raw.graded_file_url || raw.native_annotation_download_url || raw.burned_overlay_download_url),
    isImageArtifact: artifactType === 'image',
    status: raw.status || 'completed',
    downloadLabel: artifactType === 'image' ? '下载批改图片' : '下载带批注结果',
    annotationObjects: normalizeAnnotationObjects(raw.annotation_objects),
    evidenceChain,
    knowledgeTags,
    teacherActions,
    gradingConfidence,
    anchorConfidence,
    // Dual artifact download URLs from backend pipeline
    // 若两个 URL 均为空串则置 null，防止调用方对空串发起无意义 fetch('')
    nativeAnnotationUrl: raw.native_annotation_download_url || raw.graded_file_url || null,
    burnedOverlayUrl: raw.burned_overlay_download_url || null,
  }
}
