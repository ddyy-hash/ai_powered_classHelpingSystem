export function buildMoocEvaluationSummary(payload = []) {
  const source = Array.isArray(payload) ? { courses: payload } : (payload || {})
  const list = Array.isArray(source.courses) ? source.courses : []
  const courseCount = list.length

  if (!courseCount) {
    return {
      courseCount: 0,
      averageProgress: 0,
      averageScore: 0,
      updatedAt: source.updated_at || '',
      syncedLoginId: source.synced_login_id || '',
      syncedOpenUid: source.synced_open_uid || '',
      connected: Boolean(source.connected),
      hasSession: Boolean(source.has_session || source.hasSession),
      authMode: source.auth_mode || source.authMode || 'none',
      sessionBoundAt: source.session_bound_at || source.sessionBoundAt || '',
      lastError: source.last_error || source.lastError || '',
      teacherStats: source.teacher_stats || {},
      courses: [],
    }
  }

  const totalProgress = list.reduce((sum, item) => sum + Number(item.progress || 0), 0)
  const totalScore = list.reduce((sum, item) => sum + Number(item.score || 0), 0)

  return {
    courseCount,
    averageProgress: Math.round(totalProgress / courseCount),
    averageScore: Math.round(totalScore / courseCount),
    updatedAt: source.updated_at || '',
    syncedLoginId: source.synced_login_id || '',
    syncedOpenUid: source.synced_open_uid || '',
    connected: Boolean(source.connected),
    hasSession: Boolean(source.has_session || source.hasSession),
    authMode: source.auth_mode || source.authMode || 'none',
    sessionBoundAt: source.session_bound_at || source.sessionBoundAt || '',
    lastError: source.last_error || source.lastError || '',
    teacherStats: source.teacher_stats || {},
    courses: list.map((item, index) => ({
      id: item.id || item.course_id || `mooc_course_${index}`,
      title: item.course_name || item.title || `MOOC 课程 ${index + 1}`,
      progress: Number(item.progress || 0),
      score: Number(item.score || 0),
      launchUrl: item.launch_url || item.launchUrl || '',
    })),
  }
}
