import { buildExerciseGenerationPayload, extractWeakPointNames } from '../src/utils/teachingActions.js'

const weakPointNames = extractWeakPointNames([
  { knowledge_point: '循环控制' },
  { name: '条件判断' },
])

if (weakPointNames.length !== 2) throw new Error('weak point extraction mismatch')

const payload = buildExerciseGenerationPayload('stu-1', [{ knowledge_point: '循环控制' }], 4)
if (payload.student_id !== 'stu-1') throw new Error('payload student mismatch')
if (payload.weak_points[0] !== '循环控制') throw new Error('payload weak point mismatch')
if (payload.count !== 4) throw new Error('payload count mismatch')

console.log('teaching actions ok')
