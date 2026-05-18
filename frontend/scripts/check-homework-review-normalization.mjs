import { normalizeHomeworkReviewResult } from '../src/utils/homeworkReview.js'

const normalized = normalizeHomeworkReviewResult({
  score: 90,
  total_score: 100,
  summary: '整体完成较好',
  artifact_type: 'document',
  issues: [
    {
      title: '条件判断问题',
      location: '第 2 段',
      reason: '边界条件覆盖不足',
      suggestion: '补充空值和最小值场景',
    },
  ],
  next_actions: ['先回看批注位置', '再修改后重新提交'],
})

if (normalized.issueCount !== 1) {
  throw new Error('issueCount mismatch')
}

if (normalized.hasArtifact !== false) {
  throw new Error('artifact flag mismatch')
}

if (normalized.summaryText !== '整体完成较好') {
  throw new Error('summaryText mismatch')
}

if (normalized.issues[0].title !== '条件判断问题') {
  throw new Error('issue normalization mismatch')
}

console.log('homework review normalization ok')
