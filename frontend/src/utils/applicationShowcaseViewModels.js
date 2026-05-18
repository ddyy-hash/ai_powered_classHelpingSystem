function createMetric(title, value, hint, tone = 'info') {
  return {
    title,
    value: Number(value || 0),
    hint,
    tone,
  }
}

function toNumber(value) {
  return Number(value || 0)
}

function toDisplayTime(value) {
  return value || ''
}

function buildStageTone(stageCount, readyForIntervention) {
  if (stageCount >= 4) return 'tone-success'
  if (readyForIntervention) return 'tone-warning'
  return 'tone-info'
}

export function buildApplicationShowcaseViewModel(payload = {}) {
  const overview = payload.overview || {}
  const studentDimension = payload.student_dimension || {}
  const teachingLoop = payload.teaching_loop || {}
  const courses = Array.isArray(payload.courses) ? payload.courses : []
  const studentCases = Array.isArray(payload.student_cases) ? payload.student_cases : []

  return {
    metrics: [
      createMetric('教师数', overview.teacher_count, '已接入并可展示的真实教师账号', 'info'),
      createMetric('课程数', overview.course_count, '来自超星同步与平台业务关联的真实课程', 'success'),
      createMetric('班级数', overview.class_count, '当前已建立展示链路的真实班级', 'info'),
      createMetric(
        '学生数',
        overview.student_count || overview.active_student_count,
        `已同步班级 ${toNumber(overview.student_count)} 人，平台内已有 ${toNumber(overview.active_student_count)} 名活跃学生`,
        'warning'
      ),
    ],
    summary: {
      homeworkCount: toNumber(overview.homework_count),
      reviewCount: toNumber(overview.review_count),
      warningCount: toNumber(overview.warning_count),
      exerciseCount: toNumber(overview.exercise_count),
    },
    studentDimension: {
      activeStudentCount: toNumber(studentDimension.active_student_count || overview.active_student_count),
      exerciseStudentCount: toNumber(studentDimension.exercise_student_count),
      evaluatedStudentCount: toNumber(studentDimension.evaluated_student_count),
      masteryStudentCount: toNumber(studentDimension.mastery_student_count),
      warningStudentCount: toNumber(studentDimension.warning_student_count),
      closedLoopStudentCount: toNumber(teachingLoop.closed_loop_student_count || overview.closed_loop_student_count),
      summary: `活跃学生 ${toNumber(studentDimension.active_student_count || overview.active_student_count)} 名 · 有测评 ${toNumber(studentDimension.evaluated_student_count)} 名 · 有掌握度 ${toNumber(studentDimension.mastery_student_count)} 名`,
      detail: `已形成闭环 ${toNumber(teachingLoop.closed_loop_student_count || overview.closed_loop_student_count)} 名 · 触发预警 ${toNumber(studentDimension.warning_student_count)} 名`,
    },
    teachingLoop: {
      closedLoopStudentCount: toNumber(teachingLoop.closed_loop_student_count || overview.closed_loop_student_count),
      submittedExerciseCount: toNumber(teachingLoop.submitted_exercise_count),
      correctExerciseCount: toNumber(teachingLoop.correct_exercise_count),
      evaluationCount: toNumber(teachingLoop.evaluation_count),
      masteryRecordCount: toNumber(teachingLoop.mastery_record_count),
      summary: `练习提交 ${toNumber(teachingLoop.submitted_exercise_count)} 次 · 练习答对 ${toNumber(teachingLoop.correct_exercise_count)} 次 · 测评 ${toNumber(teachingLoop.evaluation_count)} 次`,
      detail: `掌握度记录 ${toNumber(teachingLoop.mastery_record_count)} 条 · 闭环学生 ${toNumber(teachingLoop.closed_loop_student_count || overview.closed_loop_student_count)} 名`,
    },
    courses: courses.map((item, index) => ({
      id: `${item.teacher_name || 'teacher'}:${item.course_name || index}:${item.class_name || 'class'}`,
      teacherName: item.teacher_name || '未命名教师',
      courseName: item.course_name || `课程 ${index + 1}`,
      className: item.class_name || '未命名班级',
      connectedLabel: item.chaoxing_connected ? '已接入超星' : '未接入超星',
      connectedTone: item.chaoxing_connected ? 'tone-success' : 'tone-warning',
      summary: `${toNumber(item.student_count)} 名学生 · ${toNumber(item.homework_count)} 份作业 · ${toNumber(item.review_count)} 次批改 · ${toNumber(item.warning_count)} 条预警`,
      activitySummary: `${toNumber(item.active_student_count)} 名活跃学生 · ${toNumber(item.submitted_exercise_count)} 次已提交练习`,
      exerciseSummary: `${toNumber(item.exercise_count)} 道练习 · 正确率 ${toNumber(item.exercise_correct_rate)}%`,
      lastSyncAt: toDisplayTime(item.last_sync_at || item.lastSyncAt),
      courseUrl: item.course_url || item.courseUrl || '',
    })),
    studentCases: studentCases.map((item, index) => {
      const stageTone = buildStageTone(toNumber(item.stage_count), Boolean(item.ready_for_intervention))
      return {
        id: item.student_id || `student-case-${index}`,
        studentId: item.student_id || '',
        studentName: item.student_name || `学生 ${index + 1}`,
        courseLabel: item.courses_label || '未关联课程',
        summary: `${toNumber(item.exercise_count)} 道练习 · ${toNumber(item.submitted_exercise_count)} 次提交 · ${toNumber(item.evaluation_count)} 次测评 · ${toNumber(item.mastery_point_count)} 条掌握度`,
        loopSummary: `作业 ${toNumber(item.homework_count)} 份 · 批改 ${toNumber(item.review_count)} 次 · 预警 ${toNumber(item.warning_count)} 条 · 平均掌握度 ${toNumber(item.avg_mastery_percent)}%`,
        latestActivityAt: toDisplayTime(item.latest_activity_at),
        readyForIntervention: Boolean(item.ready_for_intervention),
        stageCount: toNumber(item.stage_count),
        stageTone,
        stageLabel: toNumber(item.stage_count) >= 4 ? '闭环已形成' : (item.ready_for_intervention ? '建议优先干预' : '持续跟进'),
      }
    }),
  }
}
