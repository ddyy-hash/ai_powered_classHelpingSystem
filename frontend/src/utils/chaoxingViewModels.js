export function buildChaoxingEvaluationSummary(payload = {}) {
  const source = payload || {}
  const list = Array.isArray(source.courses) ? source.courses : []
  const hwList = Array.isArray(source.homework) ? source.homework : []

  return {
    accountName: source.account_name || source.accountName || '',
    displayName: source.display_name || source.displayName || '',
    schoolName: source.school_name || source.schoolName || '',
    syncedUsername: source.synced_username || source.syncedUsername || '',
    courseCount: Number(source.course_count || source.courseCount || list.length || 0),
    classCount: Number(source.class_count || source.classCount || 0),
    studentCount: Number(source.student_count || source.studentCount || 0),
    homeworkCount: Number(source.homework_count || source.homeworkCount || hwList.length || 0),
    connected: Boolean(source.connected),
    hasSession: Boolean(source.has_session || source.hasSession),
    authMode: source.auth_mode || source.authMode || 'none',
    lastTestAt: source.last_test_at || source.lastTestAt || '',
    lastTestStatus: source.last_test_status || source.lastTestStatus || 'not_tested',
    lastError: source.last_error || source.lastError || '',
    syncStatus: source.sync_status || source.syncStatus || 'idle',
    lastSyncAt: source.last_sync_at || source.lastSyncAt || source.updated_at || '',
    sessionBoundAt: source.session_bound_at || source.sessionBoundAt || '',
    courses: list.map((item, index) => ({
      id: item.course_id || item.id || `chaoxing_course_${index}`,
      classId: item.class_id || item.classId || '',
      title: item.course_name || item.title || `超星课程 ${index + 1}`,
      className: item.class_name || item.className || '',
      teacherName: item.teacher_name || item.teacherName || '',
      studentCount: Number(item.student_count || item.studentCount || 0),
      courseUrl: item.course_url || item.courseUrl || '',
    })),
    homework: hwList.map((item, index) => ({
      workId: item.work_id || item.workId || `hw_${index}`,
      title: item.title || item.name || `作业 ${index + 1}`,
      status: item.status || '',
      score: item.score ?? null,
      fullScore: Number(item.full_score || item.fullScore || 100),
      startTime: item.start_time || item.startTime || '',
      endTime: item.end_time || item.endTime || '',
      workType: item.work_type || item.workType || 'homework',
      courseId: item.course_id || item.courseId || '',
      classId: item.class_id || item.classId || '',
      courseName: item.course_name || item.courseName || '',
    })),
  }
}
