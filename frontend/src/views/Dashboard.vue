<template>
  <div class="workspace-page workspace-page--premium">
    <Transition name="loader-fade">
      <div v-if="isLoading" class="splash-overlay">
        <div class="splash-premium">
          <div class="splash-premium__spinner"></div>
          <p class="splash-premium__text">正在加载工作台...</p>
        </div>
      </div>
    </Transition>

    <div class="premium-backdrop" aria-hidden="true">
      <div class="premium-backdrop__gradient"></div>
    </div>

    <div class="dash-hero dash-hero--premium">
      <div class="dash-hero__content">
        <p class="section-label section-label--premium">{{ workspaceLabel }}</p>
        <h2 class="dash-hero__title">{{ heroTitle }}</h2>
        <p class="dash-hero__desc">{{ heroDescription }}</p>
      </div>
      <div class="dash-hero__actions">
        <router-link to="/chat" class="btn-primary btn-primary--premium">进入智能问答</router-link>
        <router-link to="/knowledge" class="btn-secondary btn-secondary--premium">查看知识资产</router-link>
      </div>
    </div>

    <div class="metric-grid metric-grid--premium">
      <div class="metric-card metric-card--premium">
        <div class="metric-card__icon metric-card__icon--primary">
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
            <circle cx="9" cy="9" r="7" stroke="currentColor" stroke-width="1.5"/>
            <path d="M15 15L18 18" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
          </svg>
        </div>
        <div class="metric-card__value">1 个</div>
        <div class="metric-card__label">统一搜索入口</div>
        <div class="metric-card__hint">跨课程、跨模块、跨角色检索</div>
      </div>
      
      <div class="metric-card metric-card--premium">
        <div class="metric-card__icon metric-card__icon--primary">
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
            <ellipse cx="10" cy="10" rx="7" ry="3" stroke="currentColor" stroke-width="1.5"/>
            <path d="M3 10V12C3 14.5 6 16.5 10 16.5C14 16.5 17 14.5 17 12V10" stroke="currentColor" stroke-width="1.5"/>
            <path d="M3 7V9C3 11.5 6 13.5 10 13.5C14 13.5 17 11.5 17 9V7" stroke="currentColor" stroke-width="1.5"/>
          </svg>
        </div>
        <div class="metric-card__value">{{ docCount }}</div>
        <div class="metric-card__label">知识文档</div>
        <div class="metric-card__hint">可用于问答、图谱与引用追踪</div>
      </div>
      
      <div class="metric-card metric-card--premium">
        <div class="metric-card__icon metric-card__icon--primary">
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
            <path d="M4 4H16V16H4V4Z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
            <path d="M4 8H16" stroke="currentColor" stroke-width="1.5"/>
            <path d="M8 4V16" stroke="currentColor" stroke-width="1.5"/>
          </svg>
        </div>
        <div class="metric-card__value">{{ homeworkCount }}</div>
        <div class="metric-card__label">作业总量</div>
        <div class="metric-card__hint">学生提交与教师批改共用同一工作台</div>
      </div>
      
      <div class="metric-card metric-card--premium" :class="`metric-card--${focusMetric.tone}`">
        <div class="metric-card__icon" :class="`metric-card__icon--${focusMetric.tone}`">
          <svg v-if="focusMetric.icon === 'alert'" width="20" height="20" viewBox="0 0 20 20" fill="none">
            <path d="M10 4V12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            <circle cx="10" cy="15" r="1" fill="currentColor"/>
            <circle cx="10" cy="10" r="7" stroke="currentColor" stroke-width="1.5"/>
          </svg>
          <svg v-else width="20" height="20" viewBox="0 0 20 20" fill="none">
            <circle cx="10" cy="10" r="7" stroke="currentColor" stroke-width="1.5"/>
            <circle cx="10" cy="10" r="3" fill="currentColor"/>
            <path d="M10 3V5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            <path d="M10 15V17" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            <path d="M3 10H5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            <path d="M15 10H17" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
          </svg>
        </div>
        <div class="metric-card__value">{{ focusMetric.value }}</div>
        <div class="metric-card__label">{{ focusMetric.label }}</div>
        <div class="metric-card__hint">{{ focusMetric.hint }}</div>
      </div>
    </div>

    <div class="workspace-split">
      <div class="workspace-stack">
        <PanelCard title="今日优先动作" subtitle="把最高价值的入口直接铺到工作台第一屏。" class="panel-card--premium">
          <div class="resource-list resource-list--premium">
            <div v-for="task in tasks" :key="task.title" class="resource-item dash-task dash-task--premium">
              <div class="dash-task__indicator" :class="`dash-task__indicator--${task.toneClass.replace('tone-', '')}`"></div>
              <div class="dash-task__body">
                <h4>{{ task.title }}</h4>
                <p>{{ task.description }}</p>
                <div class="meta-row">
                  <span class="tone-pill" :class="task.toneClass">{{ task.meta }}</span>
                  <router-link :to="task.to" class="link-inline link-inline--premium">立即进入 →</router-link>
                </div>
              </div>
            </div>
          </div>
        </PanelCard>

        <PanelCard title="最近知识资产" subtitle="面向问答、图谱、画像和教学复用的统一素材底座。" class="panel-card--premium">
          <div v-if="recentDocuments.length" class="resource-list resource-list--premium">
            <div v-for="doc in recentDocuments" :key="doc.id" class="resource-item resource-item--premium">
              <h4>{{ doc.title }}</h4>
              <p>{{ doc.course }} · {{ doc.status }} · {{ doc.chunks }} 个知识块</p>
              <div class="meta-row">
                <span class="chip chip--premium">{{ doc.updatedAt }}</span>
              </div>
            </div>
          </div>
          <InfoState v-else title="知识资产尚未准备" description="上传课件、讲义或实验资料后，这里会显示最近索引结果。"/>
        </PanelCard>
        <PanelCard title="中国大学 MOOC" subtitle="展示中国大学 MOOC 植入后的课程同步结果与快速入口。" class="panel-card--premium">
          <div v-if="moocOverview.courseCount" class="resource-list resource-list--premium">
            <div class="resource-item resource-item--premium">
              <h4>已同步 {{ moocOverview.courseCount }} 门课程</h4>
              <p>平均学习进度 {{ moocOverview.averageProgress }}% · 平均成绩 {{ moocOverview.averageScore }} 分</p>
              <p>最近同步时间：{{ moocOverview.updatedAt || '刚刚' }}</p>
              <p v-if="moocOverview.syncedLoginId">同步账号：{{ moocOverview.syncedLoginId }}</p>
              <p v-if="moocOverview.syncedOpenUid">openUid：{{ moocOverview.syncedOpenUid }}</p>
              <p v-if="moocOverview.teacherStats?.studentCountPosition !== undefined">
                教师侧班级位置：{{ moocOverview.teacherStats.studentCountPosition }}
              </p>
            </div>
            <div
              v-for="course in moocOverview.courses.slice(0, 3)"
              :key="course.id"
              class="resource-item resource-item--premium"
            >
              <h4>{{ course.title }}</h4>
              <p>学习进度 {{ course.progress || 0 }}% · 成绩 {{ course.score || 0 }} 分</p>
              <div class="meta-row">
                <a v-if="course.launchUrl" :href="course.launchUrl" target="_blank" rel="noreferrer" class="link-inline link-inline--premium">打开 MOOC 课程 →</a>
              </div>
            </div>
          </div>
          <InfoState v-else title="MOOC 尚未同步" description="在平台接入里填入您的中国大学 MOOC 账号密码，点击同步课程目录，这里会显示您的在学课程数据。" />
        </PanelCard>

        <PanelCard
          v-if="isTeacher"
          title="智慧课程应用案例台"
          subtitle="直接展示后端数据库与超星同步产生的真实课程、班级与教学闭环数据。"
          class="panel-card--premium"
        >
          <div v-if="applicationShowcaseView.courses.length" class="workspace-stack">
            <div class="workspace-grid columns-2">
              <div
                v-for="metric in applicationShowcaseView.metrics"
                :key="metric.title"
                class="resource-item resource-item--premium"
              >
                <h4>{{ metric.title }}</h4>
                <p>{{ metric.value }}</p>
                <small>{{ metric.hint }}</small>
              </div>
            </div>

            <div class="resource-item resource-item--premium">
              <h4>学生维度证明</h4>
              <p>{{ applicationShowcaseView.studentDimension.summary }}</p>
              <p>{{ applicationShowcaseView.studentDimension.detail }}</p>
            </div>

            <div class="resource-item resource-item--premium">
              <h4>平台闭环数据</h4>
              <p>作业 {{ applicationShowcaseView.summary.homeworkCount }} 份 · 批改 {{ applicationShowcaseView.summary.reviewCount }} 次 · 预警 {{ applicationShowcaseView.summary.warningCount }} 条 · 练习 {{ applicationShowcaseView.summary.exerciseCount }} 道</p>
              <p>{{ applicationShowcaseView.teachingLoop.summary }}</p>
              <p>{{ applicationShowcaseView.teachingLoop.detail }}</p>
            </div>

            <div v-if="applicationShowcaseView.studentCases.length" class="resource-list resource-list--premium">
              <div
                v-for="student in applicationShowcaseView.studentCases.slice(0, 4)"
                :key="student.id"
                class="resource-item resource-item--premium"
              >
                <h4>{{ student.studentName }}</h4>
                <p>{{ student.courseLabel }}</p>
                <p>{{ student.summary }}</p>
                <p>{{ student.loopSummary }}</p>
                <div class="meta-row">
                  <span class="tone-pill" :class="student.stageTone">{{ student.stageLabel }}</span>
                  <span v-if="student.latestActivityAt" class="chip chip--premium">{{ student.latestActivityAt }}</span>
                </div>
              </div>
            </div>

            <div class="resource-list resource-list--premium">
              <div
                v-for="course in applicationShowcaseView.courses.slice(0, 4)"
                :key="course.id"
                class="resource-item resource-item--premium"
              >
                <h4>{{ course.courseName }}</h4>
                <p>{{ course.teacherName }} · {{ course.className }}</p>
                <p>{{ course.summary }}</p>
                <p>{{ course.activitySummary }}</p>
                <p>{{ course.exerciseSummary }}</p>
                <div class="meta-row">
                  <span class="tone-pill" :class="course.connectedTone">{{ course.connectedLabel }}</span>
                  <span v-if="course.lastSyncAt" class="chip chip--premium">{{ course.lastSyncAt }}</span>
                  <a v-if="course.courseUrl" :href="course.courseUrl" target="_blank" rel="noreferrer" class="link-inline link-inline--premium">打开课程 →</a>
                </div>
              </div>
            </div>
          </div>
          <InfoState
            v-else
            title="尚未形成可展示案例"
            description="先在平台接入中绑定并同步超星课程，系统就会把真实课程、班级与平台闭环数据汇总到这里。"
          />
        </PanelCard>
      </div>

      <div class="workspace-stack">
        <PanelCard title="核心能力面板" subtitle="竞赛题目中最关键的功能都能从这里一跳直达。" class="panel-card--premium">
          <div class="dash-caps dash-caps--premium">
            <router-link v-for="cap in capabilities" :key="cap.to" :to="cap.to" class="dash-cap dash-cap--premium">
              <div class="dash-cap__icon" :style="`--cap-color:${cap.color}`">
                <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                  <circle cx="8" cy="8" r="3" :fill="cap.color" opacity="0.9"/>
                  <circle cx="8" cy="8" r="6" :stroke="cap.color" stroke-width="1" opacity="0.3"/>
                </svg>
              </div>
              <span>{{ cap.label }}</span>
            </router-link>
          </div>
        </PanelCard>

        <PanelCard title="推荐路径" subtitle="根据当前角色自动调整下一步建议。" class="panel-card--premium">
          <div class="timeline-list timeline-list--premium">
            <div v-for="(item, i) in recommendations" :key="item.title" class="timeline-item dash-timeline dash-timeline--premium">
              <div class="dash-timeline__num">{{ i + 1 }}</div>
              <div>
                <h4>{{ item.title }}</h4>
                <p>{{ item.description }}</p>
              </div>
            </div>
          </div>
        </PanelCard>

        <PanelCard
          v-if="isTeacher && (teacherFocusKnowledgePoints.length || teacherTopTrigger)"
          title="班级风险焦点"
          subtitle="把预警趋势里的重点知识点直接推到首页，方便老师先看整体再进入驾驶舱。"
          class="panel-card--premium"
        >
          <div class="timeline-list timeline-list--premium">
            <div
              v-for="(item, index) in teacherFocusKnowledgePoints.slice(0, 3)"
              :key="`${item.knowledgePoint}-${index}`"
              class="timeline-item dash-timeline dash-timeline--premium"
            >
              <div class="dash-timeline__num">{{ index + 1 }}</div>
              <div>
                <h4>{{ item.knowledgePoint }}</h4>
                <p>{{ item.count }} 条活跃预警与该知识点相关，建议尽快安排讲评或补救练习。</p>
              </div>
            </div>
            <div v-if="teacherTopTrigger" class="timeline-item dash-timeline dash-timeline--premium">
              <div class="dash-timeline__num">!</div>
              <div>
                <h4>主要触发因子</h4>
                <p>当前班级最常见的风险触发因子是 {{ teacherTopTrigger }}。</p>
              </div>
            </div>
          </div>
        </PanelCard>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { homeworkApi, platformGatewayApi, portraitApi, ragApi, warningApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { buildApplicationShowcaseViewModel } from '@/utils/applicationShowcaseViewModels'
import {
  buildDashboardDocuments,
  buildStudentDashboardState,
  buildTeacherDashboardState,
  resolveDashboardStudentId,
} from '@/utils/dashboardWorkspace'
import { buildMoocEvaluationSummary } from '@/utils/moocViewModels'
import { getUserRole, getWorkspaceLabel } from '@/utils/workspace'
import InfoState from '@/components/ui/InfoState.vue'
import PanelCard from '@/components/ui/PanelCard.vue'

const authStore = useAuthStore()
const role = computed(() => getUserRole(authStore.user))
const isTeacher = computed(() => role.value === 'teacher' || role.value === 'admin')
const workspaceLabel = computed(() => getWorkspaceLabel(role.value))

const docCount = ref(0)
const homeworkCount = ref(0)
const warningCount = ref(0)
const recentDocuments = ref([])
const isLoading = ref(true)
const teacherInsights = ref({ priority_students: [], actions: [] })
const teacherTrendCards = ref([])
const teacherFocusKnowledgePoints = ref([])
const teacherTopTrigger = ref('')
const learningPath = ref([])
const studentSnapshot = ref({ mastery: null, weakPointCount: 0 })
const applicationShowcase = ref({ overview: {}, courses: [] })
const moocSummary = ref({ course_count: 0, updated_at: null, courses: [] })
const dashboardStudentId = computed(() => resolveDashboardStudentId(authStore.user))
const applicationShowcaseView = computed(() => buildApplicationShowcaseViewModel(applicationShowcase.value))
const moocOverview = computed(() => buildMoocEvaluationSummary(moocSummary.value))

const heroTitle = computed(() => `欢迎回来，${authStore.user?.username || (isTeacher.value ? '老师' : '同学')}`)
const heroDescription = computed(() => {
  if (isTeacher.value) return '这里聚合了班级风险、批改队列、知识更新与教学建议，帮助你更快完成干预与决策。'
  return '这里是你的学习工作台，统一收纳问答、作业反馈、知识关系和阶段性成长洞察。'
})

const focusMetric = computed(() => {
  if (isTeacher.value) return { 
    icon: 'alert', 
    value: `${warningCount.value} 条`, 
    label: '活跃预警', 
    hint: '班级风险与干预动作联动', 
    tone: warningCount.value > 0 ? 'warning' : 'success' 
  }
  return {
    icon: 'radar',
    value: studentSnapshot.value.mastery !== null ? `${studentSnapshot.value.mastery}%` : '—',
    label: '当前掌握度',
    hint: studentSnapshot.value.weakPointCount
      ? `识别到 ${studentSnapshot.value.weakPointCount} 个薄弱点，建议按路径逐步修复`
      : '来自画像与阶段评估的综合判断',
    tone: 'success'
  }
})

const capabilities = computed(() => {
  const base = [
    { to: '/chat', label: '智能问答', color: '#0f766e' },
    { to: '/knowledge', label: '知识资产', color: '#14b8a6' },
    { to: '/graph', label: '知识图谱', color: '#0d9488' },
    { to: '/homework', label: '作业批注', color: '#115e59' },
    { to: '/exercise', label: '练习中心', color: '#0d9488' },
    { to: '/portrait', label: '学习画像', color: '#64748b' },
    { to: '/integrations', label: '中国大学MOOC', color: '#2563eb' },
  ]
  if (isTeacher.value) base.push({ to: '/warning', label: '预警驾驶舱', color: '#dc2626' })
  return base
})

const tasks = computed(() => {
  if (isTeacher.value) return [
    {
      title: teacherInsights.value.priority_students[0]?.student
        ? `优先关注 ${teacherInsights.value.priority_students[0].student}`
        : '优先处理高风险学生',
      description: teacherInsights.value.priority_students[0]?.description || '查看近期成绩波动、作业缺失和投入异常学生。',
      meta: teacherInsights.value.priority_students[0]?.trigger || `${warningCount.value} 条待处理`,
      toneClass: warningCount.value ? 'tone-warning' : 'tone-success',
      to: '/warning'
    },
    { title: '检查批改队列', description: '集中处理待批改作业、文档预览和精细化批注入口。', meta: `${homeworkCount.value} 份作业`, toneClass: 'tone-info', to: '/homework' }
  ]
  return [
    { title: '发起知识问答', description: '基于课程资料进行多轮追问，保留引用来源与下一步建议。', meta: `${docCount.value} 份知识素材`, toneClass: 'tone-info', to: '/chat' },
    { title: '回看最近作业反馈', description: '从作业批注里定位问题，串联到知识图谱和推荐练习。', meta: `${homeworkCount.value} 份作业`, toneClass: 'tone-success', to: '/homework' },
    { title: '开始今日练习', description: 'AI 根据你的薄弱点推荐靶向练习，或上传批注作业自动生成。', meta: '智能推荐', toneClass: 'tone-info', to: '/exercise' }
  ]
})

const recommendations = computed(() => {
  if (isTeacher.value) {
    const dynamic = [
      ...teacherInsights.value.actions.map((item, index) => ({
        title: `建议 ${index + 1}`,
        description: item
      })),
      ...teacherFocusKnowledgePoints.value.slice(0, 2).map((item) => ({
        title: `班级焦点：${item.knowledgePoint}`,
        description: `当前有 ${item.count} 条活跃预警与该知识点相关，建议联动讲评与补救练习。`,
      })),
      ...teacherTrendCards.value
    ]
    if (dynamic.length) return dynamic
    return [
      { title: '更新课程知识资产', description: '补充新课件和实验资料，提升问答和图谱质量。' },
      { title: '联动预警与画像', description: '把风险信号回接到学生画像与个性化练习方案。' },
      { title: '检查批注质量', description: '验证精细化批注是否覆盖关键错误与上下文解释。' }
    ]
  }
  return [
    ...(learningPath.value.length
      ? learningPath.value.map((item) => ({ title: item.title, description: item.description }))
      : [
          { title: '先查知识图谱', description: '用知识关系理解本周重点与先修链路。' },
          { title: '再追问难点', description: '将困惑带入智能问答，拿到引用式解释。' },
          { title: '最后回到画像', description: '结合评估结果确认下一轮增量练习方向。' }
        ])
  ]
})

function resetTeacherState() {
  warningCount.value = 0
  teacherInsights.value = { priority_students: [], actions: [] }
  teacherTrendCards.value = []
  teacherFocusKnowledgePoints.value = []
  teacherTopTrigger.value = ''
  applicationShowcase.value = { overview: {}, courses: [] }
}

function resetStudentState() {
  learningPath.value = []
  studentSnapshot.value = { mastery: null, weakPointCount: 0 }
}

async function loadDashboard(currentRole, studentId, isCancelled) {
  const baseTasks = [
    ragApi.listDocuments('default'),
    homeworkApi.statistics(),
    platformGatewayApi.moocSummary(),
  ]
  if (currentRole === 'teacher' || currentRole === 'admin') {
    baseTasks.push(platformGatewayApi.applicationShowcase())
  }
  const [documentsResult, homeworkResult, moocResult, showcaseResult] = await Promise.allSettled(baseTasks)

  if (isCancelled()) {
    return
  }

  if (documentsResult.status === 'fulfilled') {
    const documentState = buildDashboardDocuments(documentsResult.value?.data)
    recentDocuments.value = documentState.recent
    docCount.value = documentState.total
  } else {
    recentDocuments.value = []
    docCount.value = 0
  }

  if (homeworkResult.status === 'fulfilled') {
    homeworkCount.value = homeworkResult.value?.data?.total_files || 0
  } else {
    homeworkCount.value = 0
  }

  if (moocResult.status === 'fulfilled') {
    moocSummary.value = moocResult.value?.data || { course_count: 0, updated_at: null, courses: [] }
  } else {
    moocSummary.value = { course_count: 0, updated_at: null, courses: [] }
  }

  if (currentRole === 'teacher' || currentRole === 'admin') {
    resetStudentState()

    const [statsResult, insightsResult, trendsResult] = await Promise.allSettled([
      warningApi.stats(),
      warningApi.insights(),
      warningApi.trends(),
    ])

    if (isCancelled()) {
      return
    }

    const teacherState = buildTeacherDashboardState(
      statsResult.status === 'fulfilled' ? statsResult.value?.data : undefined,
      insightsResult.status === 'fulfilled' ? insightsResult.value?.data : undefined,
      trendsResult.status === 'fulfilled' ? trendsResult.value?.data : undefined
    )

    warningCount.value = teacherState.warningCount
    teacherInsights.value = teacherState.insights
    teacherTrendCards.value = teacherState.trendCards
    teacherFocusKnowledgePoints.value = teacherState.focusKnowledgePoints
    teacherTopTrigger.value = teacherState.topTrigger
    applicationShowcase.value = showcaseResult?.status === 'fulfilled'
      ? (showcaseResult.value?.data || { overview: {}, courses: [] })
      : { overview: {}, courses: [] }
    return
  }

  resetTeacherState()

  if (!studentId) {
    resetStudentState()
    return
  }

  const [portraitResult, pathResult] = await Promise.allSettled([
    portraitApi.get(studentId),
    portraitApi.learningPath(studentId),
  ])

  if (isCancelled()) {
    return
  }

  const studentState = buildStudentDashboardState(
    portraitResult.status === 'fulfilled' ? portraitResult.value?.data : undefined,
    pathResult.status === 'fulfilled' ? pathResult.value?.data : undefined
  )

  learningPath.value = studentState.learningPath
  studentSnapshot.value = studentState.snapshot
}

watch(
  [role, dashboardStudentId],
  ([currentRole, studentId], _previous, onCleanup) => {
    let cancelled = false

    onCleanup(() => {
      cancelled = true
    })

    if (currentRole === 'guest') {
      isLoading.value = false
      recentDocuments.value = []
      docCount.value = 0
      homeworkCount.value = 0
      resetTeacherState()
      resetStudentState()
      return
    }

    if (currentRole === 'student' && !studentId) {
      isLoading.value = true
      return
    }

    isLoading.value = true

    void (async () => {
      try {
        await loadDashboard(currentRole, studentId, () => cancelled)
      } finally {
        if (!cancelled) {
          isLoading.value = false
        }
      }
    })()
  },
  { immediate: true }
)
</script>

<style scoped>
.workspace-page--premium {
  position: relative;
  max-width: 1100px;
  margin-left: auto;
  margin-right: auto;
  padding: 24px 24px 48px;
  box-sizing: border-box;
  width: 100%;
}

.splash-overlay {
  position: fixed;
  top: 0; left: 0;
  width: 100%; height: 100%;
  z-index: 9999;
  background: var(--warm-100);
  backdrop-filter: blur(12px);
  display: flex;
  align-items: center;
  justify-content: center;
}
.splash-premium {
  text-align: center;
}
.splash-premium__spinner {
  width: 40px;
  height: 40px;
  margin: 0 auto 16px;
  border: 2px solid var(--warm-200);
  border-top-color: var(--brown-600);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin {
  to { transform: rotate(360deg); }
}
.splash-premium__text {
  font-size: 14px;
  color: var(--warm-ink-72);
  letter-spacing: 0.05em;
}
.loader-fade-leave-active {
  transition: opacity 0.4s ease-out;
}
.loader-fade-leave-to {
  opacity: 0;
}

.premium-backdrop {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  z-index: -1;
  pointer-events: none;
  background: var(--warm-100);
}
.premium-backdrop__gradient {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 80% 50% at 50% 0%, rgba(255,255,255,0.8) 0%, transparent 50%),
    linear-gradient(180deg, var(--warm-100) 0%, var(--warm-50) 100%);
}

.dash-hero--premium {
  position: relative;
  padding: 32px 36px;
  border-radius: 24px;
  background: linear-gradient(135deg, rgba(255,255,255,0.85) 0%, rgba(255,255,255,0.7) 100%);
  backdrop-filter: blur(20px) saturate(180%);
  -webkit-backdrop-filter: blur(20px) saturate(180%);
  border: 1px solid rgba(255, 255, 255, 0.5);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  animation: fade-in-up 0.5s ease-out both;
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.06),
    0 2px 8px rgba(0, 0, 0, 0.02),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
}
.dash-hero__content {
  flex: 1;
}
.dash-hero__title {
  font-size: clamp(22px, 2.5vw, 30px);
  margin-bottom: 8px;
  font-family: var(--font-display2);
  color: var(--warm-ink);
  letter-spacing: -0.02em;
  font-weight: 600;
}
.dash-hero__desc {
  color: var(--warm-ink-72);
  line-height: 1.6;
  max-width: 520px;
  font-size: 14px;
}
.dash-hero__actions {
  display: flex;
  gap: 12px;
  flex-shrink: 0;
}

.btn-primary--premium {
  background: linear-gradient(135deg, var(--brown-300) 0%, var(--brown-400) 100%);
  color: #0c120e !important;
  border: none;
  font-weight: 600;
  box-shadow: 0 4px 16px rgba(251, 191, 36, 0.15);
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}
.btn-primary--premium:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(251, 191, 36, 0.25);
  filter: brightness(1.05);
}

.btn-secondary--premium {
  background: #ffffff;
  border: 1px solid var(--premium-border-hi);
  color: var(--warm-ink-72);
  padding: 9px 20px;
  border-radius: var(--r-full);
  font-size: 13px;
  font-weight: 600;
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}
.btn-secondary--premium:hover {
  border-color: var(--brown-400);
  color: var(--brown-700);
  box-shadow: 0 4px 12px rgba(20, 184, 166, 0.08);
}

.section-label--premium {
  display: inline-block;
  padding: 4px 14px;
  border-radius: var(--r-full);
  background: rgba(251, 191, 36, 0.08);
  border: 1px solid rgba(251, 191, 36, 0.2);
  color: #b4a27a;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.15em;
  text-transform: uppercase;
  margin-bottom: 12px;
}

.metric-grid--premium {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin: 24px 0;
}
.metric-card--premium {
  background: #ffffff;
  border: 1px solid var(--premium-border);
  border-radius: 20px;
  padding: 24px;
  box-shadow: var(--premium-shadow-card);
  transition: all 0.25s ease;
}
.metric-card--premium:hover {
  transform: translateY(-2px);
  box-shadow: var(--premium-shadow-panel);
  border-color: var(--premium-border-hi);
}
.metric-card__icon {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}
.metric-card__icon--primary {
  background: linear-gradient(135deg, rgba(20, 184, 166, 0.1) 0%, rgba(13, 148, 136, 0.15) 100%);
  color: var(--brown-700);
}
.metric-card__icon--success {
  background: linear-gradient(135deg, #d1fae5 0%, #a7f3d0 100%);
  color: #059669;
}
.metric-card__icon--warning {
  background: linear-gradient(135deg, #ffedd5 0%, #fed7aa 100%);
  color: #ea580c;
}
.metric-card__value {
  font-size: 28px;
  font-weight: 700;
  color: var(--warm-ink);
  margin-bottom: 4px;
  font-family: var(--font-display2);
  letter-spacing: -0.02em;
}
.metric-card__label {
  font-size: 14px;
  font-weight: 600;
  color: var(--warm-ink-72);
  margin-bottom: 4px;
}
.metric-card__hint {
  font-size: 12px;
  color: var(--warm-ink-48);
  line-height: 1.4;
}

.panel-card--premium :deep(.panel-card) {
  background: #ffffff;
  border: 1px solid var(--premium-border);
  box-shadow: var(--premium-shadow-card);
  border-radius: 20px;
}

.resource-list--premium {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.resource-item--premium {
  padding: 16px;
  background: rgba(120, 113, 108, 0.03);
  border: 1px solid var(--premium-border);
  border-radius: 12px;
  transition: all 0.2s ease;
}
.resource-item--premium:hover {
  background: rgba(120, 113, 108, 0.05);
  border-color: var(--premium-border-hi);
}

.dash-task--premium {
  display: flex;
  gap: 14px;
  align-items: stretch;
  padding: 16px;
  background: rgba(120, 113, 108, 0.03);
  border: 1px solid var(--premium-border);
  border-radius: 12px;
  transition: all 0.2s ease;
}
.dash-task--premium:hover {
  background: rgba(120, 113, 108, 0.05);
  border-color: var(--premium-border-hi);
}
.dash-task__indicator {
  width: 3px;
  border-radius: 3px;
  flex-shrink: 0;
}
.dash-task__indicator--info {
  background: var(--brown-500);
}
.dash-task__indicator--success {
  background: #10b981;
}
.dash-task__indicator--warning {
  background: #f59e0b;
}
.dash-task__body {
  flex: 1;
}
.dash-task__body h4 {
  font-size: 14px;
  font-weight: 600;
  color: var(--warm-ink);
  margin-bottom: 4px;
}
.dash-task__body p {
  font-size: 13px;
  color: var(--warm-ink-72);
  margin-bottom: 10px;
  line-height: 1.5;
}

.chip--premium {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: var(--r-full);
  background: rgba(20, 184, 166, 0.08);
  border: 1px solid rgba(20, 184, 166, 0.15);
  color: var(--brown-700);
  font-size: 11px;
  font-weight: 500;
  transition: all 0.3s ease;
}
.link-inline--premium {
  color: var(--brown-700);
  font-weight: 600;
  font-size: 12px;
  transition: color 0.15s ease;
}
.link-inline--premium:hover {
  color: var(--brown-600);
}

.dash-caps--premium {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}
.dash-cap--premium {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px 10px;
  border-radius: 16px;
  background: #ffffff;
  border: 1px solid var(--premium-border);
  box-shadow: var(--premium-shadow-card);
  transition: all 0.25s ease;
  text-align: center;
  font-size: 13px;
  font-weight: 500;
  color: var(--warm-ink-72);
}
.dash-cap--premium:hover {
  background: #ffffff;
  border-color: var(--brown-400);
  transform: translateY(-2px);
  color: var(--warm-ink);
  box-shadow: var(--premium-shadow-panel);
}
.dash-cap__icon {
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  background: rgba(120, 113, 108, 0.06);
}

.timeline-list--premium {
  display: flex;
  flex-direction: column;
  gap: 0;
}
.dash-timeline--premium {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  padding: 16px 0;
  border-bottom: 1px solid var(--premium-border);
}
.dash-timeline--premium:last-child {
  border-bottom: none;
}
.dash-timeline__num {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--warm-100);
  border: 1px solid var(--premium-border);
  color: var(--brown-700);
  font-size: 13px;
  font-weight: 700;
}
.dash-timeline--premium h4 {
  font-size: 14px;
  font-weight: 600;
  color: var(--warm-ink);
  margin-bottom: 4px;
}
.dash-timeline--premium p {
  font-size: 13px;
  color: var(--warm-ink-72);
  line-height: 1.5;
}

@keyframes fade-in-up {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 1024px) {
  .metric-grid--premium {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 900px) {
  .dash-hero--premium {
    flex-direction: column;
    align-items: stretch;
    padding: 24px;
  }
  .dash-hero__actions {
    justify-content: flex-start;
  }
  .metric-grid--premium {
    grid-template-columns: repeat(2, 1fr);
  }
  .dash-caps--premium {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 600px) {
  .metric-grid--premium {
    grid-template-columns: 1fr;
  }
  .dash-caps--premium {
    grid-template-columns: 1fr;
  }
}
</style>
