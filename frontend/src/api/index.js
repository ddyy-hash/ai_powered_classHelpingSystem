import axios from 'axios'
import {
  buildConfigCreatePayload,
  buildConfigGetPath,
  buildConfigSetPath,
} from '@/utils/configApiPaths'

// 将工具列表统一整理成后端期望的数据结构。
function _normalizeTools(tools) {
  if (!tools || tools.length === 0) return null
  if (typeof tools[0] === 'string') {
    return tools.map(id => ({ id }))
  }
  if (typeof tools[0] === 'object') {
    return tools
  }
  return null
}

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 300000  // 300秒超时，支持文件上传和大图片AI处理
})

api.code = {
  execute: (data) => api.post('/code/execute', {
    code: data.code,
    language: data.language,
    timeout: data.timeout || 15,
    stdin: data.stdin || null
  })
}

api.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  res => res.data,
  async error => {
    if (error.response?.status === 401) {
      // 登录接口返回 401 表示用户名或密码错误，不尝试 refresh，直接抛出
      const isLoginRequest = error.config?.url?.includes('/auth/login')
      if (isLoginRequest) {
        return Promise.reject(error)
      }
      const refreshToken = localStorage.getItem('refreshToken')
      if (refreshToken) {
        try {
          const res = await axios.post('/api/v1/auth/refresh', { refresh_token: refreshToken })
          if (res.data.code === 200) {
            localStorage.setItem('token', res.data.data.access_token)
            localStorage.setItem('refreshToken', res.data.data.refresh_token)
            error.config.headers.Authorization = `Bearer ${res.data.data.access_token}`
            return api.request(error.config)
          }
        } catch (e) {
          localStorage.removeItem('token')
          localStorage.removeItem('refreshToken')
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(error)
  }
)

export const authApi = {
  login: (data) => {
    const formData = new URLSearchParams()
    formData.append('username', data.username)
    formData.append('password', data.password)
    return api.post('/auth/login', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
    })
  },
  register: (data) => api.post('/auth/register', data),
  logout: () => api.post('/auth/logout'),
  refresh: (data) => api.post('/auth/refresh', data),
  me: () => api.get('/auth/me'),
  updateProfile: (data) => api.patch('/auth/me', data),
  changePassword: (data) => api.patch('/auth/password', data)
}

export const modelCredentialsApi = {
  mine: () => api.get('/model-credentials/me'),
  saveMine: (provider, data) => api.put(`/model-credentials/me/${provider}`, data),
  deleteMine: (provider) => api.delete(`/model-credentials/me/${provider}`),
  listUsers: () => api.get('/model-credentials/users'),
  userCredentials: (userId) => api.get(`/model-credentials/users/${userId}`),
  saveUserCredential: (userId, provider, data) => api.put(`/model-credentials/users/${userId}/${provider}`, data),
  deleteUserCredential: (userId, provider) => api.delete(`/model-credentials/users/${userId}/${provider}`),
}

export const rolesApi = {
  list: () => api.get('/roles'),
  get: (id) => api.get(`/roles/${id}`),
  create: (data) => api.post('/roles', data),
  update: (id, data) => api.put(`/roles/${id}`, data),
  delete: (id) => api.delete(`/roles/${id}`),
  permissions: (id) => api.get(`/roles/${id}/permissions`)
}

export const homeworkApi = {
  upload: (formData) => api.post('/homework/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),
  download: (id) => api.get(`/homework/${id}/download`),
  get: (id) => api.get(`/homework/${id}`),
  delete: (id) => api.delete(`/homework/${id}`),
  list: (params) => api.get('/homework', { params }),
  presigned: (id) => api.get(`/homework/${id}/presigned`),
  statistics: () => api.get('/homework/statistics/summary'),
  updateStatus: (id, status) =>
    api.patch(`/homework/${id}/status`, null, { params: { status } })
}

export const portraitApi = {
  get: (studentId) => api.get(`/portrait/${studentId}`),
  pushTeacherReport: (studentId) => api.post(`/portrait/${studentId}/teacher-report/push`),
  learningPath: (studentId, courseId) => api.get(`/portrait/${studentId}/learning-path`, { params: courseId ? { course_id: courseId } : {} }),
  strengths: (studentId, courseId) => api.get(`/portrait/${studentId}/strengths`, { params: courseId ? { course_id: courseId } : {} }),
  weaknesses: (studentId, courseId) => api.get(`/portrait/${studentId}/weaknesses`, { params: courseId ? { course_id: courseId } : {} }),
  progress: (studentId) => api.get(`/portrait/${studentId}/progress`),
  compare: (data) => api.post('/portrait/compare', data),
  update: (studentId, data) => api.put(`/portrait/${studentId}`, data),

  // ── 全景画像新接口 ──────────────────────────────────────────────
  /** 聚合全景画像数据（首屏一次加载所有模块） */
  panoramic: (studentId, courseId) =>
    api.get(`/portrait/${studentId}/panoramic`, {
      params: courseId ? { course_id: courseId } : {}
    }),

  /** 能力维度评分（多维进度条 + 雷达图） */
  abilityDimensions: (studentId, courseId) =>
    api.get(`/portrait/${studentId}/ability-dimensions`, {
      params: courseId ? { course_id: courseId } : {}
    }),

  /** 学习统计汇总（综合评分、周环比、四宫格指标） */
  learningStats: (studentId, courseId) =>
    api.get(`/portrait/${studentId}/learning-stats`, {
      params: courseId ? { course_id: courseId } : {}
    }),

  /** 获取本周学习目标 */
  weeklyGoal: (studentId, courseId) =>
    api.get(`/portrait/${studentId}/weekly-goal`, {
      params: courseId ? { course_id: courseId } : {}
    }),

  /** 更新本周学习目标（教师专用） */
  updateWeeklyGoal: (studentId, total, courseId) =>
    api.put(`/portrait/${studentId}/weekly-goal`, {
      total,
      ...(courseId ? { course_id: courseId } : {})
    }),

  /** 雷达图对比数据 */
  radarData: (studentId, { courseId, compareWith = 'target', historyDate } = {}) =>
    api.get(`/portrait/${studentId}/radar-data`, {
      params: {
        ...(courseId ? { course_id: courseId } : {}),
        compare_with: compareWith,
        ...(historyDate ? { history_date: historyDate } : {})
      }
    }),

  // ── 实时学情动态接口 ─────────────────────────────────────────────
  /** 实时掌握度快照（直接读 mastery_records，答题后即时刷新） */
  realtime: (studentId) => api.get(`/portrait/${studentId}/realtime`),

  /** 知识图谱节点实时点亮状态 */
  graphLive: (studentId) => api.get(`/portrait/${studentId}/graph-live`),

  /** 学习行为流（每次答题/批改的掌握度变化历史） */
  activityStream: (studentId, limit = 20) =>
    api.get(`/portrait/${studentId}/activity-stream`, { params: { limit } }),

  /** 作业批改历史（得分 + 评价 + 错题列表） */
  homeworkReviews: (studentId, limit = 10) =>
    api.get(`/portrait/${studentId}/homework-reviews`, { params: { limit } }),

  /** 提交 RAG 对话反馈（有帮助/没帮助） */
  ragFeedback: (studentId, payload) => api.post(`/portrait/${studentId}/feedback`, payload),
}

export const knowledgeApi = {
  points: {
    create: (data) => api.post('/knowledge/points', data),
    get: (id) => api.get(`/knowledge/points/${id}`),
    update: (id, data) => api.put(`/knowledge/points/${id}`, data),
    delete: (id) => api.delete(`/knowledge/points/${id}`),
    list: (params) => api.get('/knowledge/points', { params }),
    search: (q, courseId) => api.get('/knowledge/points', { params: { q, course_id: courseId } })
  },
  graph: {
    create: (data) => api.post('/knowledge/graph', data),
    get: (id) => api.get(`/knowledge/graph/${id}`),
    update: (id, data) => api.put(`/knowledge/graph/${id}`, data),
    delete: (id) => api.delete(`/knowledge/graph/${id}`),
    list: () => api.get('/knowledge/graph'),
    getNode: (nodeId) => api.get(`/knowledge/graph/nodes/${nodeId}`),
    createNode: (data) => api.post('/knowledge/graph/nodes', data),
    deleteNode: (nodeId) => api.delete(`/knowledge/graph/nodes/${nodeId}`),
    getNeighbors: (nodeId) => api.get(`/knowledge/graph/nodes/${nodeId}/neighbors`),
    createEdge: (data) => api.post('/knowledge/graph/edges', data),
    deleteEdge: (params) => api.delete('/knowledge/graph/edges', { params }),
    query: (data) => api.post('/knowledge/graph/query', data),
    path: (data) => api.post('/graph/search/path', data)
  },
  vector: {
    create: (data) => api.post('/knowledge/vector', data),
    search: (data) => api.post('/knowledge/vector/search', data),
    stats: () => api.get('/knowledge/vector/stats')
  },
  chunk: {
    create: (data) => api.post('/knowledge/chunk', data),
    list: (params) => api.get('/knowledge/chunk', { params }),
    get: (id) => api.get(`/knowledge/chunk/${id}`)
  },
  embedding: {
    encode: (data) => api.post('/knowledge/embedding/encode', data),
    batch: (data) => api.post('/knowledge/embedding/batch', data)
  },
  faiss: {
    create: (data) => api.post('/knowledge/faiss', data),
    search: (data) => api.post('/knowledge/faiss/search', data),
    stats: () => api.get('/knowledge/faiss/stats')
  },
  es: {
    index: (data) => api.post('/knowledge/es/index', data),
    search: (data) => api.post('/knowledge/es/search', data),
    stats: () => api.get('/knowledge/es/stats')
  },
  queryRewrite: (data) => api.post('/knowledge/query_rewrite', data),
  router: (data) => api.post('/knowledge/router', data),
  search: (data) => api.post('/knowledge/search', data),
  fusion: (data) => api.post('/knowledge/fusion', data),
  rerank: (data) => api.post('/knowledge/rerank', data),
  research: {
    runtime: (params) => api.get('/knowledge/research/runtime', { params }),
    registry: () => api.get('/knowledge/research/registry'),
    preload: (params) => api.post('/knowledge/research/preload', null, { params })
  }
}

export const ragApi = {
  chat: (data) => api.post('/chat/message', {
    message: data.query || data.message,
    student_id: data.student_id || 'guest',
    session_id: data.session_id,
    mode: data.mode || 'general',
    course_id: data.course_id || null,
    context: data.context || {},
    tools: _normalizeTools(data.tools)
  }),

  chatStream: (data) => {
    const token = localStorage.getItem('token')

    // kimi-k2.5 只接受固定的 top_p=0.95（强制 0.95，非 0.9）
    const effectiveTopP = (data.model === 'kimi-k2.5' || data.model === undefined)
      ? 0.95
      : (data.topP !== undefined ? data.topP : 0.9)

    const payload = {
      message: data.query || data.message || '',
      student_id: data.student_id || 'guest',
      session_id: data.session_id || `chat_${data.mode || 'general'}`,
      mode: data.mode || 'general',
      context: data.context || {},
      model: data.model || 'kimi-k2.5',
      temperature: data.temperature !== undefined ? data.temperature : 0.7,
      top_p: effectiveTopP,
      max_tokens: data.maxTokens || 4096,
      frequency_penalty: data.frequencyPenalty !== undefined ? data.frequencyPenalty : 0,
      presence_penalty: data.presencePenalty !== undefined ? data.presencePenalty : 0,
      tools: _normalizeTools(data.tools),
      thinking: data.thinking || false,
      course_id: data.course_id || null
    }

    return fetch('/api/v1/chat/message/stream', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify(payload)
    })
  },

  health: () => api.get('/knowledge/rag/health'),
  history: (studentId, page = 1, pageSize = 20) => api.get(`/knowledge/rag/history/${studentId}`, {
    params: { page, page_size: pageSize }
  }),
  getSessionHistory: (sessionId) => api.get(`/knowledge/rag/history/session/${sessionId}`),
  clearHistory: (sessionId) => api.delete(`/knowledge/rag/history/session/${sessionId}`),

  ragChat: (data) => api.post('/knowledge/rag/chat', {
    query: data.query || data.message,
    student_id: data.student_id,
    session_id: data.session_id,
    course_id: data.course_id || null,
    use_rewrite: data.use_rewrite !== false,
    use_rerank: data.use_rerank || false,
    top_k: data.top_k || 5
  }),

  upload: (formData) => api.post('/knowledge/rag/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),

  listDocuments: (courseId = 'default') => api.get('/knowledge/rag/documents', { params: { course_id: courseId } }),

  deleteDocument: (filename) => api.delete(`/knowledge/rag/documents/by-filename/${encodeURIComponent(filename)}`)
}

export const feedbackApi = {
  submit: (data) => api.post('/feedback/submit', data),
  list: (params) => api.get('/feedback', { params }),
  stats: () => api.get('/feedback/stats')
}

export const evaluationApi = {
  assess: (data) => api.post('/evaluate/assess', data),
  history: (studentId) => api.get(`/evaluate/history/${studentId}`),
  summary: (studentId) => api.get(`/evaluate/summary/${studentId}`),
  masteryHistory: (studentId, params) => api.get(`/evaluate/mastery/history/${studentId}`, { params }),
}

export const warningApi = {
  list: (params) => api.get('/warning', { params }),
  update: (id, data) => api.put(`/warning/${id}`, data),
  stats: (params) => api.get('/warning/stats', { params }),
  insights: () => api.get('/warning/insights'),
  trends: () => api.get('/warning/trends'),
  analyze: (data) => api.post('/warning/analyze', data),
  studentWarnings: (studentId) => api.get(`/warning/student/${studentId}`),
  notify: (studentId, warningId, channel) => api.post(`/warning/notify?student_id=${studentId}&warning_id=${warningId}&channel=${channel}`)
}

export const configApi = {
  get: (key, options) => api.get(buildConfigGetPath(key, options)),
  set: (key, value, options) => api.put(buildConfigSetPath(key, options), { value }),
  create: (key, value, options) => api.post('/config', buildConfigCreatePayload(key, value, options)),
  list: (params) => api.get('/config/', { params })
}

export const chatSessionApi = {
  listSessions: (studentId, page = 1, pageSize = 20) =>
    api.get(`/chat/sessions/${studentId}`, { params: { page, page_size: pageSize } }),
  getHistory: (sessionId, limit = 50) =>
    api.get(`/chat/history/${sessionId}`, { params: { limit } }),
}

export const homeworkGenApi = {
  // 生成作业
  generate: (data) => api.post('/homework-gen/generate', data),
  // 下载作业 PDF
  download: (homeworkId) => api.get(`/homework-gen/download/${homeworkId}`),
  // 获取作业列表
  list: (params) => api.get('/homework-gen/list', { params }),
  // 获取作业详情
  detail: (homeworkId) => api.get(`/homework-gen/detail/${homeworkId}`),
  // 获取可选课程列表
  courses: () => api.get('/homework-gen/courses'),
  // 删除作业
  delete: (homeworkId) => api.delete(`/homework-gen/${homeworkId}`)
}

export const reviewApi = {
  // 兼容旧版批改接口命名。
  grade: (homeworkId, course) => {
    const fd = new FormData()
    fd.append('homework_id', homeworkId)
    if (course) fd.append('course', course)
    return api.post('/homework_review/grade', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  get: (reviewId) => api.get(`/homework_review/${reviewId}`),
  download: (reviewId) => api.get(`/homework_review/${reviewId}/download`, { responseType: 'blob' }),
  list: (params) => api.get('/homework_review/list', { params }),
  delete: (reviewId) => api.delete(`/homework_review/${reviewId}`),

  uploadReference: (course, file) => {
    const formData = new FormData()
    formData.append('course', course)
    formData.append('file', file)
    return api.post('/homework_review/reference/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },

  /**
   * 流式批改（SSE）— 实时推送每道题批改进度
   * 后端：POST /homework_review/stream-grade/{homeworkId}
   * 返回原生 fetch Response，调用方用 ReadableStream 逐行读取 SSE 事件
   *
   * 事件序列：
   *   document_preprocessed → layout_ready → question_regions_ready
   *   → question_scored × N → annotation_overlay_updated × N → completed | error
   */
  gradeStream: (homeworkId) => {
    const token = localStorage.getItem('token')
    return fetch(`/api/v1/homework_review/stream-grade/${homeworkId}`, {
      method: 'POST',
      headers: {
        'Accept': 'text/event-stream',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      }
    })
  },

  /**
   * 后台批改 — 服务器端 asyncio.create_task，不依赖浏览器连接
   * POST /homework_review/background-grade/{homeworkId}
   * 立即返回，批改在服务器后台继续运行
   */
  gradeBackground: (homeworkId) =>
    api.post(`/homework_review/background-grade/${homeworkId}`),

  /**
   * 查询后台批改状态
   * GET /homework_review/background-grade/{homeworkId}/status
   */
  gradeBackgroundStatus: (homeworkId) =>
    api.get(`/homework_review/background-grade/${homeworkId}/status`)
}

export const exerciseApi = {
  recommendations: (studentId) => api.get(`/exercise/recommendations/${studentId}`),
  recommend:       (studentId) => api.get(`/exercise/recommend/${studentId}`),
  generate:        (data)      => api.post('/exercise/generate', data),

  // 增量式个性化训练
  drillSession:    (data)                    => api.post('/exercise/drill/session', data),
  drillGrade:      (data)                    => api.post('/exercise/drill/grade', data),
  drillStatus:     (studentId)               => api.get(`/exercise/drill/status/${studentId}`),
  generateTiered:  (data)      => api.post('/exercise/generate-tiered', data),  // 分层题库（更快）
  generateSimple:  (data)      => api.post('/exercise/generate/simple', data),
  worksheet:       (data)      => api.post('/exercise/worksheet', data),
  get:             (exerciseId)             => api.get(`/exercise/${exerciseId}`),
  submit:          (exerciseId, data)       => api.post(`/exercise/${exerciseId}/submit`, data),

  // 答题历史
  history:         (studentId, params) => api.get(`/exercise/history/${studentId}`, { params }),
  historyStats:    (studentId)         => api.get(`/exercise/history/${studentId}/stats`),

  generateFromDocx: (formData) => api.post('/exercise-from-docx/upload-and-generate', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),
  batchGenerate: (data) => api.post('/exercise-from-docx/batch-generate', data),
  getCourses:       ()            => api.get('/exercise-from-docx/courses'),
  getKnowledgePoints: (courseName) => api.get('/exercise-from-docx/knowledge-points', { params: { course_name: courseName } }),
  getCacheStats:  () => api.get('/exercise-from-docx/cache-stats'),
  clearCache:     () => api.post('/exercise-from-docx/cache-clear'),

  // 按课程章节进度
  courseProgress: (studentId, courseName) => api.get(`/exercise/course-progress/${studentId}`, {
    params: courseName ? { course_name: courseName } : {}
  }),

  // 题库管理
  questionBankStats:  ()       => api.get('/question-bank/stats'),
  questionBankList:   (params) => api.get('/question-bank', { params }),
  questionBankImport: ()       => api.post('/question-bank/import', {}),
}

export const homeworkDocxApi = {
  generateFromDocx: (formData) => api.post('/homework-from-docx/generate', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),
  generateJsonFromDocx: (formData) => api.post('/homework-from-docx/generate-json', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

export const agentApi = {
  list: () => api.get('/agent'),
  get: (agentId) => api.get(`/agent/${agentId}`),
  create: (data) => api.post('/agent', data),
  update: (agentId, data) => api.put(`/agent/${agentId}`, data),
  delete: (agentId) => api.delete(`/agent/${agentId}`),

  chat: (data) => api.post('/agent/chat', {
    message: data.message,
    student_id: data.student_id || 'guest',
    session_id: data.session_id,
    files: data.files || null
  }),

  chatStream: (data) => {
    const token = localStorage.getItem('token')
    return fetch('/api/v1/agent/chat/stream', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify({
        message: data.message,
        student_id: data.student_id || 'guest',
        session_id: data.session_id,
        files: data.files || null,
        model: data.model || 'kimi-k2.5',
        temperature: data.temperature,
        max_tokens: data.maxTokens || 4096,
        top_p: data.topP || 0.9,
        frequency_penalty: data.frequencyPenalty || 0,
        presence_penalty: data.presencePenalty || 0,
        use_memory: data.use_memory !== undefined ? data.use_memory : true,
        agent_type: data.agent_type || 'tutor',
        personality: data.personality || 'balanced',
        custom_prompt: data.custom_prompt || ''
      })
    })
  },
  listTools: () => api.get('/agent/tools/list'),
  getAvailableTools: () => api.get('/agent/tools/available'),
  getToolPermissions: (agentType) => api.get(`/agent/tools/permissions/${agentType}`),
  uploadFile: (sessionId, file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post(`/agent/tools/upload/${sessionId}`, formData, {
      headers: { 'Content-Type': undefined }
    })
  },
  listFiles: (sessionId) => api.get(`/agent/tools/files/${sessionId}`),
  knowledgeSearch: (data) => api.post('/agent/tools/knowledge_search', {
    query: data.query,
    limit: data.limit || 5,
    course_id: data.course_id
  }),
  tavilySearch: (data) => api.post('/agent/tools/tavily_search', {
    query: data.query,
    max_results: data.max_results || 5
  }),
  readTool: (data) => api.post('/agent/tools/read', {
    file_path: data.file_path,
    start_line: data.start_line,
    end_line: data.end_line
  }),
  editTool: (data) => api.post('/agent/tools/edit', {
    file_path: data.file_path,
    action: data.action,
    content: data.content,
    path: data.path
  }),

  getTypes: () => api.get('/agent/types/list'),

  getMemory: (sessionId) => api.get(`/agent/memory/${sessionId}`),
  addMemory: (sessionId, data) => api.post(`/agent/memory/${sessionId}`, {
    content: data.content,
    importance: data.importance || 1.0,
    tags: data.tags || ''
  }),
  clearMemory: (sessionId) => api.delete(`/agent/memory/${sessionId}`),

  getHooks: () => api.get('/agent/hooks'),

  getTasks: () => api.get('/agent/tasks'),
  getTaskStatus: (taskId) => api.get(`/agent/tasks/${taskId}`),

}

export const agentTemplateApi = {
  list: () => api.get('/agent/template'),
  get: (templateId) => api.get(`/agent/template/${templateId}`),
  create: (data) => api.post('/agent/template', data)
}

export const agentDeployApi = {
  deploy: (data) => api.post('/agent/deploy', data),
  status: (agentId) => api.get(`/agent/deploy/${agentId}/status`)
}

export const platformGatewayApi = {
  list: () => api.get('/adapt/gateway/platforms'),
  status: (platform) => api.get(`/adapt/gateway/status/${platform}`),
  getConfig: (platform) => api.get(`/adapt/gateway/config/${platform}`),
  saveConfig: (platform, data) => api.post(`/adapt/gateway/config/${platform}`, data),
  logs: (platform, params) => api.get(`/adapt/gateway/logs/${platform}`, { params }),
  sync: (platform) => api.post(`/adapt/gateway/sync/${platform}`),
  test: (platform) => api.post(`/adapt/gateway/test/${platform}`),
  getMyDingTalkBinding: () => api.get('/adapt/gateway/dingtalk/bindings/me'),
  saveMyDingTalkBinding: (data) => api.put('/adapt/gateway/dingtalk/bindings/me', data),
  deleteMyDingTalkBinding: () => api.delete('/adapt/gateway/dingtalk/bindings/me'),
  testMyDingTalkBinding: () => api.post('/adapt/gateway/dingtalk/bindings/me/test'),
  syncMyDingTalkBinding: () => api.post('/adapt/gateway/dingtalk/bindings/me/sync'),
  getMyDingTalkBindingLogs: (params) => api.get('/adapt/gateway/dingtalk/bindings/me/logs', { params }),
  getMyDingTalkBindingAuthUrl: (params) => api.get('/adapt/gateway/dingtalk/bindings/me/auth-url', { params }),
  syncMyDingTalkBindingOrg: () => api.post('/adapt/gateway/dingtalk/bindings/me/sync/org'),
  getUserDingTalkBinding: (userId) => api.get(`/adapt/gateway/dingtalk/bindings/users/${userId}`),
  saveUserDingTalkBinding: (userId, data) => api.put(`/adapt/gateway/dingtalk/bindings/users/${userId}`, data),
  deleteUserDingTalkBinding: (userId) => api.delete(`/adapt/gateway/dingtalk/bindings/users/${userId}`),
  testUserDingTalkBinding: (userId) => api.post(`/adapt/gateway/dingtalk/bindings/users/${userId}/test`),
  syncUserDingTalkBinding: (userId) => api.post(`/adapt/gateway/dingtalk/bindings/users/${userId}/sync`),
  getUserDingTalkBindingLogs: (userId, params) => api.get(`/adapt/gateway/dingtalk/bindings/users/${userId}/logs`, { params }),
  getUserDingTalkBindingAuthUrl: (userId, params) => api.get(`/adapt/gateway/dingtalk/bindings/users/${userId}/auth-url`, { params }),
  syncUserDingTalkBindingOrg: (userId) => api.post(`/adapt/gateway/dingtalk/bindings/users/${userId}/sync/org`),
  dingtalkAppStatus: () => api.get('/adapt/gateway/dingtalk/app/status'),
  dingtalkAppAuthExchange: (data) => api.post('/adapt/gateway/dingtalk/app/auth/exchange', data),
  dingtalkAppLoginExchange: (data) => api.post('/adapt/gateway/dingtalk/app/login/exchange', data),
  dingtalkAppIdentities: () => api.get('/adapt/gateway/dingtalk/app/identities'),
  dingtalkAppCallbackLogs: (params) => api.get('/adapt/gateway/dingtalk/app/callback/logs', { params }),
  dingtalkAppBindIdentity: (userId, data) => api.put(`/adapt/gateway/dingtalk/app/identities/users/${userId}`, data),
  dingtalkAppAuthUrl: (params) => api.get('/adapt/gateway/dingtalk/app/auth-url', { params }),
  dingtalkAppSyncOrg: () => api.post('/adapt/gateway/dingtalk/app/sync/org'),
  chaoxingSummary: () => api.get('/adapt/gateway/chaoxing/summary'),
  chaoxingTest: () => api.post('/adapt/gateway/chaoxing/test'),
  chaoxingSync: () => api.post('/adapt/gateway/chaoxing/sync'),
  chaoxingQrStart: (data) => api.post('/adapt/gateway/chaoxing/qr/start', data || {}),
  chaoxingQrStatus: (sessionId) => api.get(`/adapt/gateway/chaoxing/qr/status/${sessionId}`),
  applicationShowcase: () => api.get('/adapt/gateway/showcase/application'),
  moocLaunchUrl: (params) => api.get('/adapt/gateway/mooc/launch-url', { params }),
  moocLoginUrl: (params) => api.get('/adapt/gateway/mooc/login-url', { params }),
  moocSummary: () => api.get('/adapt/gateway/mooc/summary'),
  moocQrStart: (data) => api.post('/adapt/gateway/mooc/qr/start', data || {}),
  moocQrStatus: (sessionId) => api.get(`/adapt/gateway/mooc/qr/status/${sessionId}`),
  moocSync: (data) => api.post('/adapt/gateway/mooc/sync', data || {}),
}

// 知识图谱接口。
export const k2graphApi = {
  status: () => api.get('/knowledge/k2graph/status'),

  graph: (params = {}) => api.get('/knowledge/k2graph/graph', { params }),

  concepts: (params = {}) => api.get('/knowledge/k2graph/concepts', { params }),

  node: (nodeId, graphType = 'wow') =>
    api.get(`/knowledge/k2graph/node/${encodeURIComponent(nodeId)}`, {
      params: { graph_type: graphType }
    }),

  path: (fromNode, toNode, maxDepth = 6, graphType = 'wow') =>
    api.post('/knowledge/k2graph/path', {
      from_node: fromNode,
      to_node: toNode,
      max_depth: maxDepth,
    }, { params: { graph_type: graphType } }),

  search: (query, nodeTypes = null, limit = 20, graphType = 'wow') =>
    api.post('/knowledge/k2graph/search', {
      query,
      node_types: nodeTypes,
      limit,
    }, { params: { graph_type: graphType } }),

  stats: (graphType = 'wow') =>
    api.get('/knowledge/k2graph/stats', { params: { graph_type: graphType } }),

  clusters: () => api.get('/knowledge/k2graph/clusters'),
}

// ─────────────────────────────────────────────────────────
// 【Graphiti】时序知识图谱接口。
// ─────────────────────────────────────────────────────────
export const graphitiApi = {
  /** Graphiti + Neo4j 健康状态与图谱统计 */
  status: () => api.get('/knowledge/graphiti/status'),

  /** 完整图谱数据（504节点/529边），供知识图谱工作区渲染 */
  fullGraph: (params = {}) => api.get('/knowledge/graphiti/graph/full', { params }),

  /** 以某节点为中心的子图（ego-network） */
  subgraph: (centerId, depth = 2, limit = 100) =>
    api.get('/knowledge/graphiti/graph/subgraph', {
      params: { center_id: centerId, depth, limit }
    }),

  /** 节点详情 + 邻居 */
  node: (nodeId) => api.get(`/knowledge/graphiti/node/${encodeURIComponent(nodeId)}`),

  /**
   * 执行混合搜索：结合 Neo4j 关键词检索与 Graphiti 语义检索。
   * @param {string} query
   * @param {string[]|null} nodeTypes 节点类型列表，例如 ['Chapter', 'KnowledgePoint']
   * @param {number} numResults 返回结果数量
   */
  search: (query, nodeTypes = null, numResults = 10) =>
    api.post('/knowledge/graphiti/search', { query, node_types: nodeTypes, num_results: numResults }),

  /**
   * 添加学习片段并写入时序图谱。
   * @param {string} name
   * @param {string} content
   * @param {string} episodeType 片段类型，可选值为 'curriculum'、'qa'、'review'
   */
  addEpisode: (name, content, episodeType = 'curriculum') =>
    api.post('/knowledge/graphiti/episode', { name, content, episode_type: episodeType }),

  /** 查询两个知识节点之间的关联路径 */
  path: (fromId, toId, maxDepth = 6) =>
    api.get('/knowledge/graphiti/path', { params: { from_id: fromId, to_id: toId, max_depth: maxDepth } }),

  /** 获取图谱社区划分结果 */
  community: () => api.get('/knowledge/graphiti/community'),
}

// 个人图谱与学习画像联动接口
export const personalGraphApi = {
  // 学习行为导入
  /** 导入单次测验结果并写入个人图谱 */
  ingestQuiz: (data) =>
    api.post('/knowledge/graphiti/ingest/quiz', data),

  /** 批量导入学习记录 */
  ingestBatch: (studentId, records) =>
    api.post('/knowledge/graphiti/ingest/batch', { student_id: studentId, records }),

  // 个人图谱分析
  /**
   * 获取个人知识图谱叠加视图。
   * @param {string} studentId 学生 ID
   * @param {string} graphType 图谱类型，支持 'java' 或 'cs'
   * @returns {object} 叠加图谱结果
   */
  overlay: (studentId, graphType = 'java') =>
    api.get('/knowledge/graphiti/personal/overlay', { params: { student_id: studentId, graph_type: graphType } }),

  /**
   * 获取个人薄弱知识点映射。
   * @param {string} studentId 学生 ID
   * @param {number} threshold 薄弱阈值，默认 0.6
   */
  weakmap: (studentId, threshold = 0.6) =>
    api.get('/knowledge/graphiti/personal/weakmap', { params: { student_id: studentId, threshold } }),

  /**
   * 获取阶段学习时间线。
   * @param {string} studentId 学生 ID
   * @param {number} days 统计天数，默认 30
   */
  timeline: (studentId, days = 30) =>
    api.get('/knowledge/graphiti/personal/timeline', { params: { student_id: studentId, days } }),

  // 图书导入与任务查询
  /**
   * 上传教材或参考书 PDF/TXT 并异步入库。
   * @param {File} file 文件对象
   * @param {string} title 书籍标题
   * @param {string} author 作者姓名
   * @returns {object} 任务 ID 与书籍 ID
   */
  uploadBook: (file, title, author = '') => {
    const form = new FormData()
    form.append('file', file)
    form.append('title', title)
    form.append('author', author)
    return api.post('/knowledge/graphiti/book/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 600000,   // 10 分钟超时，适配较大 PDF 解析任务
    })
  },

  /** 查询图书导入任务状态 */
  bookStatus: (taskId) =>
    api.get(`/knowledge/graphiti/book/status/${taskId}`),

  /** 获取已导入图书列表 */
  bookList: (limit = 20) =>
    api.get('/knowledge/graphiti/book/list', { params: { limit } }),

  // 与画像系统同步
  /**
   * 根据画像系统的 mastery_records 同步个人图谱。
   * @param {string} studentId 学生 ID
   * @returns {object} 同步结果
   */
  syncFromPortrait: (studentId) =>
    api.post('/knowledge/graphiti/personal/sync-from-portrait', null, {
      params: { student_id: studentId }
    }),

  /**
   * 汇总个人图谱与画像系统的 mastery_records 数据。
   * @param {string} studentId 学生 ID
   * @returns {object} 画像摘要
   */
  portraitSummary: (studentId) =>
    api.get('/knowledge/graphiti/personal/portrait-summary', {
      params: { student_id: studentId }
    }),
}

// A 层：统一知识点中间层
export const knowledgeMiddlewareApi = {
  initDb: () => api.post('/knowledge/middleware/init-db'),
  syncFromPoints: () => api.post('/knowledge/middleware/sync-from-points'),
  createPoint: (data) => api.post('/knowledge/middleware/points', data),
  searchPoints: (params) => api.get('/knowledge/middleware/points', { params }),
  getPoint: (ukpId) => api.get(`/knowledge/middleware/points/${ukpId}`),
  getCrossRefs: (ukpId) => api.get(`/knowledge/middleware/cross-refs/${ukpId}`),
  addCrossRef: (data) => api.post('/knowledge/middleware/cross-refs', data),
  transferRecommend: (data) => api.post('/knowledge/middleware/transfer-recommend', data),
  prerequisiteMap: (ukpId, depth = 2) => api.get('/knowledge/middleware/prerequisite-map', { params: { ukp_id: ukpId, depth } }),
  listSubjects: () => api.get('/knowledge/middleware/subjects'),
}

// B 层：跨课程融合分析引擎
export const fusionEngineApi = {
  initDb: () => api.post('/fusion/init-db'),
  ingestEvent: (data) => api.post('/fusion/ingest', data),
  studentCrossCurriculum: (studentId, days = 30) => api.get(`/fusion/student/${studentId}/cross-curriculum`, { params: { days } }),
  classCommonErrors: (params) => api.get('/fusion/class/common-errors', { params }),
  classKnowledgeHeatmap: (params) => api.get('/fusion/class/knowledge-heatmap', { params }),
  transferOpportunities: (studentId, limit = 10) => api.get('/fusion/knowledge/transfer-opportunities', { params: { student_id: studentId, limit } }),
  listEvents: (params) => api.get('/fusion/events', { params }),
}

// D 层：教学决策支持接口
export const teachingDecisionApi = {
  errorReport: (data) => api.post('/teaching/decision/error-report', data),
  errorReportStream: (data) => {
    const token = localStorage.getItem('token')
    return fetch(`/api/v1/teaching/decision/error-report/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(data),
    })
  },
  getInterventions: (data) => api.post('/teaching/decision/interventions', data),
  teachingSequence: (params) => api.get('/teaching/decision/teaching-sequence', { params }),
  dashboard: (params) => api.get('/teaching/decision/dashboard', { params }),
  reportSummary: (params) => api.get('/teaching/decision/report/summary', { params }),
}

// 课程管理接口
export const courseApi = {
  list:       (activeOnly = true) => api.get('/courses', { params: { active_only: activeOnly } }),
  get:        (courseId)          => api.get(`/courses/${courseId}`),
  create:     (data)              => api.post('/courses', data),
  update:     (courseId, data)    => api.put(`/courses/${courseId}`, data),
  deactivate: (courseId)          => api.delete(`/courses/${courseId}`),
}

// 班级管理接口
export const classApi = {
  // 基础管理
  list: (params) => api.get('/class', { params }),
  create: (data) => api.post('/class', data),
  get: (classId) => api.get(`/class/${classId}`),

  // 学生成员管理
  addStudent: (classId, data) => api.post(`/class/${classId}/students`, data),
  removeStudent: (classId, studentId) => api.delete(`/class/${classId}/students/${studentId}`),

  // 班级分析
  overview: (classId) => api.get(`/class/${classId}/overview`),
  ragAnalysis: (classId, params) => api.get(`/class/${classId}/rag-analysis`, { params }),
}

export default api
