import { summarizePortrait, summarizeWarnings } from '../src/utils/viewModels.js'

const portrait = summarizePortrait(
  {
    mastery: 66,
    focus: 59,
    completion: 71,
    risk: '中风险',
    weak_points: [
      {
        knowledge_point: '条件判断',
        issue_count: 2,
        latest_source: '第 2 段：边界判断遗漏',
      },
    ],
    evidence: [{ label: '条件判断', source: '第 2 段：边界判断遗漏' }],
    next_actions: ['先完成条件判断专项练习'],
  },
  {
    recommendations: {
      recommendations: [
        {
          exercise_id: 'rec_1',
          knowledge_point: '条件判断',
          reason: '最近作业中重复出错',
          difficulty: 'easy',
          exercise_type: 'choice',
        },
      ],
    },
  }
)

if (portrait.weakPoints.length !== 1) {
  throw new Error('portrait weakPoints mismatch')
}

if (portrait.recommendedExercises.length !== 1) {
  throw new Error('portrait recommendedExercises mismatch')
}

const warnings = summarizeWarnings([
  {
    id: 'warn_1',
    student: '张三',
    level: 'high',
    trigger: '循环控制',
    evidence: [{ label: '循环控制', source: '第 12 行：循环边界错误' }],
    suggestions: ['先回看最近作业中的循环题'],
  },
])

if (warnings.list[0].evidence.length !== 1) {
  throw new Error('warning evidence mismatch')
}

if (warnings.list[0].suggestions.length !== 1) {
  throw new Error('warning suggestions mismatch')
}

console.log('learning diagnosis viewmodels ok')
