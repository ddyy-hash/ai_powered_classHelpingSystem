export function extractWeakPointNames(items = []) {
  return (items || [])
    .map((item) => item?.knowledge_point || item?.name || item)
    .filter(Boolean)
}

export function buildExerciseGenerationPayload(studentId, weakPoints = [], count = 3, courseName = '') {
  const payload = {
    student_id: studentId,
    weak_points: extractWeakPointNames(weakPoints),
    difficulty: 'medium',
    count,
    exercise_type: 'choice',
  }

  if (courseName) {
    payload.course_name = courseName
  }

  return payload
}
