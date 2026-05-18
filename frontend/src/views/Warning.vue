<script setup>
import { computed, onMounted, ref, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { homeworkApi, warningApi, teachingDecisionApi, portraitApi, ragApi } from '@/api'
import { useCourseStore } from '@/stores/course'
import { buildWarningDashboardViewModel, extractWarningKnowledgeSignals } from '@/utils/warningDashboardViewModels'
import { summarizeWarnings } from '@/utils/viewModels'
import { summarizeWarningTrends } from '@/utils/warningInsights'
import FilterPills from '@/components/ui/FilterPills.vue'
import InfoState from '@/components/ui/InfoState.vue'
import MetricCard from '@/components/ui/MetricCard.vue'
import PageHero from '@/components/ui/PageHero.vue'
import PanelCard from '@/components/ui/PanelCard.vue'

// ── 主 Tab 状态 ─────────────────────────────────────────────
const activeTab = ref('warning')

const activeFilter = ref('all')
const courseStore = useCourseStore()
const activeCourse = ref(courseStore.courseName)       // 默认当前选中课程
const activeKnowledgePoint = ref('all')
const studentQuery = ref('')
const warningData = ref({ list: [], stats: [], rawStats: {} })
const insightData = ref({ common_knowledge_points: [], class_actions: [] })
const trendData = ref({})
const availableCourses = ref([])      // 从后端 stats 接口获取

const filters = [
  { label: '全部', value: 'all' },
  { label: '高风险', value: 'high' },
  { label: '中风险', value: 'medium' },
  { label: '低风险', value: 'low' },
]

const trends = computed(() =>
  summarizeWarningTrends(warningData.value.list, warningData.value.rawStats || {}, trendData.value || {})
)

const dashboardView = computed(() =>
  buildWarningDashboardViewModel(warningData.value.list, {
    level: activeFilter.value,
    course: activeCourse.value,
    knowledgePoint: activeKnowledgePoint.value,
    studentQuery: studentQuery.value,
  })
)

const heatmapStyle = computed(() => ({
  '--heatmap-columns': `${Math.max(dashboardView.value.knowledgeColumns.length, 1)}`,
}))

const actionFeed = computed(() => {
  const items = []

  dashboardView.value.topKnowledgePoints.slice(0, 2).forEach((item) => {
    items.push({
      title: `聚焦知识点：${item.knowledgePoint}`,
      description: `当前有 ${item.warningCount} 条预警、${item.studentCount} 名学生涉及该知识点，平均掌握缺口 ${item.averageGapPercent}% 。`,
    })
  })

  dashboardView.value.studentRows.slice(0, 2).forEach((row) => {
    items.push({
      title: `优先跟进：${row.student}`,
      description: `${row.coursesLabel || '未分类课程'}中累计 ${row.activeWarningCount} 条预警，优先处理 ${row.highlightKnowledgePoints.join('、') || '当前风险'}。`,
    })
  })

  trends.value.slice(0, 2).forEach((trend) => {
    items.push({
      title: trend.title,
      description: trend.description,
    })
  })

  ;(insightData.value.class_actions || []).forEach((item) => {
    items.push({
      title: '班级动作',
      description: item,
    })
  })

  ;(insightData.value.common_knowledge_points || []).slice(0, 2).forEach((item) => {
    items.push({
      title: `共性薄弱点：${item.knowledge_point}`,
      description: `后端洞察已识别 ${item.count} 次相关风险信号，建议结合讲评与补救练习联动处理。`,
    })
  })

  return items.slice(0, 8)
})

function toneClass(tone) {
  if (tone === 'danger') return 'tone-danger'
  if (tone === 'info') return 'tone-info'
  if (tone === 'success') return 'tone-success'
  return 'tone-warning'
}

async function loadWarnings() {
  try {
    const courseParam = activeCourse.value !== 'all' ? activeCourse.value : undefined
    const listParams  = { page: 1, page_size: 50, ...(courseParam ? { course_name: courseParam } : {}) }
    const statsParams = courseParam ? { course_name: courseParam } : {}

    let [listRes, statsRes, insightsRes, trendsRes] = await Promise.all([
      warningApi.list(listParams),
      warningApi.stats(statsParams),
      warningApi.insights(),
      warningApi.trends(),
    ])

    // 从 stats 获取可用课程列表（后端返回 available_courses）
    const statsData = statsRes?.data || {}
    if (statsData.available_courses?.length) {
      availableCourses.value = statsData.available_courses
    }

    const existingItems = listRes?.data?.items ?? []
    if (!existingItems.length) {
      const homeworkRes = await homeworkApi.list({ page: 1, page_size: 100 })
      const studentIds = [
        ...new Set((homeworkRes?.data?.items ?? []).map((item) => item.student_id).filter(Boolean)),
      ]
      if (studentIds.length) {
        await warningApi.analyze({ student_ids: studentIds })
        ;[listRes, statsRes, trendsRes] = await Promise.all([
          warningApi.list(listParams),
          warningApi.stats(statsParams),
          warningApi.trends(),
        ])
        insightsRes = await warningApi.insights()
        if (statsRes?.data?.available_courses?.length) {
          availableCourses.value = statsRes.data.available_courses
        }
      }
    }

    warningData.value = {
      ...summarizeWarnings(listRes?.data, statsData),
      rawStats: statsData,
    }
    insightData.value = insightsRes?.data || { common_knowledge_points: [], class_actions: [] }
    trendData.value = trendsRes?.data || {}
  } catch (error) {
    console.error('加载预警数据失败：', error)
    ElMessage.error('加载预警数据失败，请检查网络或稍后重试。')
    warningData.value = { list: [], stats: [], rawStats: {} }
    insightData.value = { common_knowledge_points: [], class_actions: [] }
    trendData.value = {}
  }
}

async function resolveWarning(item) {
  try {
    await warningApi.update(item.id, { status: 'resolved' })
    ElMessage.success('预警已处理。')
    await loadWarnings()
  } catch {
    ElMessage.success('已更新为已处理。')
    item.status = 'resolved'
  }
}

async function notifyWarning(item) {
  try {
    await warningApi.notify(item.studentId, item.id, 'dingtalk')
    ElMessage.success('通知已发送。')
  } catch {
    ElMessage.error('通知发送失败。')
  }
}

onMounted(loadWarnings)

// ══════════════════════════════════════════════════════════
// 预警卡 - 展开画像详情
// ══════════════════════════════════════════════════════════
const expandedCardId = ref(null)
const cardPortraitCache = ref({})   // { [studentId]: panoramicData }
const cardPortraitLoading = ref({}) // { [studentId]: bool }

async function toggleCardExpand(item) {
  const sid = item.studentId || item.student_id
  if (!sid) return

  if (expandedCardId.value === item.id) {
    expandedCardId.value = null
    return
  }
  expandedCardId.value = item.id

  if (cardPortraitCache.value[sid]) return  // already loaded

  cardPortraitLoading.value = { ...cardPortraitLoading.value, [sid]: true }
  try {
    const res = await portraitApi.panoramic(sid)
    cardPortraitCache.value = {
      ...cardPortraitCache.value,
      [sid]: res?.data || res || {},
    }
  } catch (e) {
    console.warn('portrait load failed', e)
    cardPortraitCache.value = { ...cardPortraitCache.value, [sid]: {} }
  } finally {
    cardPortraitLoading.value = { ...cardPortraitLoading.value, [sid]: false }
  }
}

function getCardPortrait(item) {
  const sid = item.studentId || item.student_id
  return cardPortraitCache.value[sid] || null
}

function isCardLoading(item) {
  const sid = item.studentId || item.student_id
  return !!cardPortraitLoading.value[sid]
}

function riskColor(level) {
  if (!level) return '#aaa'
  const l = String(level).toLowerCase()
  if (l === 'high' || l === '高风险') return '#f56c6c'
  if (l === 'medium' || l === '中风险') return '#e6a23c'
  return '#67c23a'
}

function dimensionBar(score) {
  const pct = Math.min(100, Math.max(0, Number(score) || 0))
  return { width: pct + '%' }
}

// ══════════════════════════════════════════════════════════
// 右侧学生画像抽屉
// ══════════════════════════════════════════════════════════
const drawerOpen = ref(false)
const drawerStudentId = ref(null)
const drawerPortrait = ref(null)
const drawerRadar = ref(null)
const drawerLoading = ref(false)

async function openPortraitDrawer(item) {
  const sid = item.studentId || item.student_id
  if (!sid) { ElMessage.warning('无法获取学生ID'); return }
  drawerStudentId.value = sid
  drawerOpen.value = true
  drawerLoading.value = true
  drawerPortrait.value = null
  drawerRadar.value = null
  try {
    const [panorRes, radarRes] = await Promise.all([
      portraitApi.panoramic(sid),
      portraitApi.radarData(sid, { compareWith: 'class_avg' }),
    ])
    drawerPortrait.value = panorRes?.data || panorRes || {}
    drawerRadar.value = radarRes?.data || radarRes || {}
  } catch (e) {
    console.warn('drawer portrait error', e)
    ElMessage.error('加载学生画像失败')
  } finally {
    drawerLoading.value = false
  }
}

function closeDrawer() {
  drawerOpen.value = false
}

function radarBarStyle(val, max) {
  const pct = Math.min(100, Math.round((Number(val) / Number(max || 100)) * 100))
  return { width: pct + '%' }
}

// ══════════════════════════════════════════════════════════
// 教学决策 Tab
// ══════════════════════════════════════════════════════════
const decisionLoading = ref(false)
const decisionSubject = ref('')
const decisionDays = ref(30)
const decisionSummary = ref(null)

const decisionDaysOptions = [
  { label: '近 7 天', value: 7 },
  { label: '近 14 天', value: 14 },
  { label: '近 30 天', value: 30 },
]

const decisionMetrics = computed(() => {
  const s = decisionSummary.value?.summary || {}
  return [
    { title: '错误模式总数', value: s.total_error_patterns ?? '--', tone: 'default', icon: 'spark' },
    { title: '高优先级', value: s.high_priority_count ?? '--', tone: 'danger', icon: 'alert' },
    { title: '涉及学生数', value: s.total_affected_students ?? '--', tone: 'warning', icon: 'alert' },
  ]
})

const decisionErrorPatterns = computed(() => decisionSummary.value?.error_patterns || [])
const decisionAdjustments = computed(() => decisionSummary.value?.teaching_adjustments || [])
const decisionPriorityStudents = computed(() => decisionSummary.value?.priority_students || [])

const expandedPatterns = ref(new Set())
function toggleExpand(idx) {
  if (expandedPatterns.value.has(idx)) {
    expandedPatterns.value.delete(idx)
  } else {
    expandedPatterns.value.add(idx)
  }
  expandedPatterns.value = new Set(expandedPatterns.value)
}

function severityClass(severity) {
  if (!severity) return 'severity-medium'
  const s = String(severity).toLowerCase()
  if (s === 'high' || s === '高') return 'severity-high'
  if (s === 'low' || s === '低') return 'severity-low'
  return 'severity-medium'
}

function severityLabel(severity) {
  if (!severity) return '中'
  const s = String(severity).toLowerCase()
  if (s === 'high' || s === '高') return '高'
  if (s === 'low' || s === '低') return '低'
  return '中'
}

async function loadDecisionSummary() {
  decisionLoading.value = true
  try {
    const res = await teachingDecisionApi.reportSummary({
      subject: decisionSubject.value || undefined,
      days: decisionDays.value,
      min_occurrence: 2,
    })
    decisionSummary.value = res?.data || res || null
  } catch (err) {
    console.error('加载教学决策数据失败：', err)
    ElMessage.error('加载教学决策数据失败，请稍后重试。')
    decisionSummary.value = null
  } finally {
    decisionLoading.value = false
  }
}

watch([decisionSubject, decisionDays], () => {
  if (activeTab.value === 'decision') {
    loadDecisionSummary()
  }
})

watch(activeTab, (tab) => {
  if (tab === 'decision' && !decisionSummary.value) {
    loadDecisionSummary()
  }
})

// ══════════════════════════════════════════════════════════
// AI 助手 Tab - RAG 班级问答
// ══════════════════════════════════════════════════════════
const ragMessages = ref([])  // { role: 'user'|'assistant', content, loading? }
const ragInput = ref('')
const ragSending = ref(false)
const ragSessionId = ref(`teacher_rag_${Date.now()}`)
const ragScrollEl = ref(null)

const ragQuickPrompts = [
  '当前班级哪些学生风险最高？',
  '最常出现的薄弱知识点是哪些？',
  '针对高风险学生，有哪些具体干预建议？',
  '这周应该重点讲评哪些内容？',
]

async function sendRagMessage(text) {
  const query = text || ragInput.value.trim()
  if (!query || ragSending.value) return
  ragInput.value = ''

  // 构建上下文：把当前预警数据的摘要注入给 RAG
  const classContext = buildClassContext()

  ragMessages.value.push({ role: 'user', content: query })
  const assistantIdx = ragMessages.value.length
  ragMessages.value.push({ role: 'assistant', content: '', loading: true })

  ragSending.value = true
  await nextTick()
  scrollRagToBottom()

  try {
    const res = await ragApi.ragChat({
      query: `[教师班级数据背景]\n${classContext}\n\n[教师提问]\n${query}`,
      student_id: 'teacher_dashboard',
      session_id: ragSessionId.value,
      use_rewrite: true,
      use_rerank: false,
      top_k: 6,
    })
    const answer = res?.data?.answer || res?.answer || '（暂无回答）'
    ragMessages.value[assistantIdx] = { role: 'assistant', content: answer, loading: false }
  } catch (e) {
    console.warn('RAG error', e)
    ragMessages.value[assistantIdx] = {
      role: 'assistant',
      content: '⚠️ 暂时无法获取回答，请检查 RAG 服务是否正常。',
      loading: false,
    }
  } finally {
    ragSending.value = false
    await nextTick()
    scrollRagToBottom()
  }
}

function buildClassContext() {
  const stats = warningData.value.rawStats || {}
  const topKPs = dashboardView.value.topKnowledgePoints.slice(0, 5)
  const topStudents = dashboardView.value.studentRows.slice(0, 5)
  const lines = [
    `预警总数: 高风险 ${stats.by_level?.high || 0} 条，中风险 ${stats.by_level?.medium || 0} 条，低风险 ${stats.by_level?.low || 0} 条`,
    `班级薄弱知识点: ${topKPs.map(k => `${k.knowledgePoint}(${k.studentCount}人, 缺口${k.averageGapPercent}%)`).join(' | ')}`,
    `重点关注学生: ${topStudents.map(s => `${s.student}(${s.activeWarningCount}条预警)`).join(' | ')}`,
  ]
  if (insightData.value.common_knowledge_points?.length) {
    lines.push(`共性薄弱点: ${insightData.value.common_knowledge_points.slice(0, 3).map(k => k.knowledge_point).join(', ')}`)
  }
  return lines.join('\n')
}

function scrollRagToBottom() {
  if (ragScrollEl.value) {
    ragScrollEl.value.scrollTop = ragScrollEl.value.scrollHeight
  }
}

function handleRagKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendRagMessage()
  }
}
</script>

<template>
  <div class="workspace-page">
    <PageHero
      eyebrow="Teacher Cockpit"
      title="预警驾驶舱"
      description="把班级风险分层、知识点热区和教师处置动作放到同一张实时工作台里。"
    />

    <!-- ── Tab 切换条 ─────────────────────────────────────── -->
    <div class="cockpit-tabs">
      <button type="button" class="cockpit-tab" :class="{ active: activeTab === 'warning' }" @click="activeTab = 'warning'">
        预警监控
      </button>
      <button type="button" class="cockpit-tab" :class="{ active: activeTab === 'decision' }" @click="activeTab = 'decision'">
        教学决策
      </button>
      <button type="button" class="cockpit-tab" :class="{ active: activeTab === 'ai' }" @click="activeTab = 'ai'">
        AI 助手
      </button>
    </div>

    <!-- ════════════════════════════════════════════════════════
         TAB: 预警监控
    ════════════════════════════════════════════════════════ -->
    <template v-if="activeTab === 'warning'">
      <div class="metric-grid">
        <MetricCard
          v-for="item in warningData.stats"
          :key="item.title"
          icon="alert"
          :value="item.value"
          :label="item.title"
          :tone="item.tone"
        />
      </div>

      <div class="workspace-split warning-layout">
        <!-- 左：筛选 -->
        <PanelCard title="筛选" subtitle="按风险等级、课程和学生快速聚焦。">
          <div class="filter-stack">
            <div class="warning-field warning-field--wide">
              <span class="warning-field__label">风险等级</span>
              <FilterPills v-model="activeFilter" :items="filters" />
            </div>

            <label class="warning-field">
              <span class="warning-field__label">班级 / 课程</span>
              <select v-model="activeCourse" class="input-field warning-select" @change="loadWarnings">
                <option value="all">全部班级</option>
                <option v-for="c in availableCourses" :key="c" :value="c">{{ c }}</option>
              </select>
            </label>

            <label class="warning-field">
              <span class="warning-field__label">知识点</span>
              <select v-model="activeKnowledgePoint" class="input-field warning-select">
                <option v-for="option in dashboardView.knowledgePointOptions" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
            </label>

            <label class="warning-field">
              <span class="warning-field__label">学生检索</span>
              <input v-model="studentQuery" type="text" class="input-field" placeholder="搜索学生或描述" />
            </label>

            <!-- 概览数字条 -->
            <div class="filter-overview">
              <div v-for="card in dashboardView.overviewCards" :key="card.title" class="fo-item">
                <strong class="fo-value">{{ card.value }}</strong>
                <span class="fo-label">{{ card.title }}</span>
              </div>
            </div>
          </div>
        </PanelCard>

        <!-- 中：预警列表 -->
        <PanelCard title="预警列表" subtitle="点击卡片展开画像详情；点击【画像】按钮查看完整分析。">
          <div class="workspace-stack">
            <div class="meta-row">
              <span class="chip">命中 {{ dashboardView.matchedWarningCount }} 条预警</span>
              <span class="chip">涉及 {{ dashboardView.matchedStudentCount }} 名学生</span>
              <span v-if="activeCourse !== 'all'" class="chip">课程：{{ activeCourse }}</span>
              <span v-if="activeKnowledgePoint !== 'all'" class="chip">知识点：{{ activeKnowledgePoint }}</span>
            </div>

            <div v-if="dashboardView.filteredWarnings.length" class="resource-list">
              <div v-for="item in dashboardView.filteredWarnings" :key="item.id">
                <!-- 预警卡主体 -->
                <div
                  class="warning-card-clean"
                  :class="{ 'wc-expanded': expandedCardId === item.id }"
                  @click="toggleCardExpand(item)"
                >
                  <!-- 第一行：学生名 + 风险等级 + 状态 -->
                  <div class="wc-header">
                    <div class="wc-header__left">
                      <span class="wc-level-dot" :class="`dot-${item.level}`"></span>
                      <span class="wc-name">{{ item.student }}</span>
                      <span class="wc-level-text" :class="`text-${item.level}`">{{ item.levelText }}</span>
                      <span v-if="item.course && item.course !== '未分类'" class="wc-course">{{ item.course }}</span>
                    </div>
                    <div class="wc-header__right">
                      <span class="wc-date">{{ item.date }}</span>
                      <span class="wc-status" :class="item.status === 'resolved' ? 'wc-status--done' : 'wc-status--active'">
                        {{ item.status === 'resolved' ? '已处理' : '待跟进' }}
                      </span>
                      <span class="wc-expand-icon">{{ expandedCardId === item.id ? '▲' : '▼' }}</span>
                    </div>
                  </div>

                  <!-- 第二行：描述 -->
                  <p class="wc-desc">{{ item.description }}</p>

                  <!-- 第三行：薄弱知识点标签 (兼容 knowledge_point / kp / name 字段) -->
                  <div v-if="item.evidence?.filter(ev => ev.knowledge_point || ev.kp || ev.name).length" class="wc-kp-row">
                    <span class="wc-kp-label">薄弱点</span>
                    <span
                      v-for="ev in item.evidence.filter(ev => ev.knowledge_point || ev.kp || ev.name).slice(0, 3)"
                      :key="ev.knowledge_point || ev.kp || ev.name"
                      class="wc-kp-tag"
                    >
                      {{ ev.knowledge_point || ev.kp || ev.name }}
                      <em v-if="ev.mastery_level != null">{{ Math.round(ev.mastery_level) }}%</em>
                    </span>
                    <span v-if="item.evidence.length > 3" class="wc-kp-more">+{{ item.evidence.length - 3 }}</span>
                  </div>

                  <!-- 第四行：操作按钮 -->
                  <div class="wc-actions" @click.stop>
                    <button type="button" class="wc-btn wc-btn--portrait" @click="openPortraitDrawer(item)">
                      完整画像
                    </button>
                    <button type="button" class="wc-btn wc-btn--ghost" @click="notifyWarning(item)">通知</button>
                    <button type="button" class="wc-btn wc-btn--primary" @click="resolveWarning(item)">标记处理</button>
                  </div>
                </div>

                <!-- 展开：画像详情 -->
                <div v-if="expandedCardId === item.id" class="wc-portrait-expand">
                  <div v-if="isCardLoading(item)" class="wc-expand-loading">
                    <span class="mini-spinner"></span> 加载画像中…
                  </div>
                  <template v-else-if="getCardPortrait(item)">
                    <div class="wcp-grid">
                      <!-- 整体得分 -->
                      <div class="wcp-block">
                        <div class="wcp-block__label">综合得分</div>
                        <div class="wcp-score-row">
                          <span
                            class="wcp-score-num"
                            :style="{ color: riskColor(getCardPortrait(item).risk) }"
                          >{{ getCardPortrait(item).overall?.score ?? getCardPortrait(item).mastery ?? '--' }}</span>
                          <div>
                            <div class="wcp-risk-badge" :style="{ color: riskColor(getCardPortrait(item).risk) }">
                              {{ getCardPortrait(item).risk || '风险未知' }}
                            </div>
                            <div class="wcp-sub">
                              周提升 {{ getCardPortrait(item).overall?.weekly_improvement ?? '--' }}%
                            </div>
                          </div>
                        </div>
                      </div>

                      <!-- 能力维度 -->
                      <div v-if="getCardPortrait(item).ability_dimensions?.length" class="wcp-block wcp-block--wide">
                        <div class="wcp-block__label">能力维度</div>
                        <div class="wcp-dims">
                          <div
                            v-for="dim in getCardPortrait(item).ability_dimensions.slice(0, 5)"
                            :key="dim.key"
                            class="wcp-dim-row"
                          >
                            <span class="wcp-dim-name">{{ dim.name }}</span>
                            <div class="wcp-dim-bar-bg">
                              <div class="wcp-dim-bar" :style="dimensionBar(dim.score)"></div>
                            </div>
                            <span class="wcp-dim-val">{{ dim.score }}</span>
                          </div>
                        </div>
                      </div>

                      <!-- 7日预测 -->
                      <div v-if="getCardPortrait(item).analytics?.prediction" class="wcp-block">
                        <div class="wcp-block__label">7 日预测</div>
                        <div class="wcp-predict">
                          <div class="wcp-predict-item">
                            <span class="wcp-predict-label">掌握度预测</span>
                            <span class="wcp-predict-val">
                              {{ Math.round((getCardPortrait(item).analytics.prediction.predicted_mastery_7d || 0) * 100) }}%
                            </span>
                          </div>
                          <div class="wcp-predict-item">
                            <span class="wcp-predict-label">风险级别</span>
                            <span
                              class="wcp-predict-val"
                              :style="{ color: riskColor(getCardPortrait(item).analytics.prediction.predicted_risk_level_7d) }"
                            >{{ getCardPortrait(item).analytics.prediction.predicted_risk_level_7d || '--' }}</span>
                          </div>
                          <p v-if="getCardPortrait(item).analytics.prediction.narrative" class="wcp-predict-narrative">
                            {{ getCardPortrait(item).analytics.prediction.narrative }}
                          </p>
                        </div>
                      </div>

                      <!-- AI 建议 -->
                      <div v-if="getCardPortrait(item).ai_suggestions?.length" class="wcp-block wcp-block--full">
                        <div class="wcp-block__label">AI 处置建议</div>
                        <ul class="wcp-suggestions">
                          <li
                            v-for="(sug, si) in getCardPortrait(item).ai_suggestions.slice(0, 4)"
                            :key="si"
                            class="wcp-suggestion-item"
                          >{{ typeof sug === 'string' ? sug : (sug.text || sug.action || '') }}</li>
                        </ul>
                      </div>

                      <!-- 无数据兜底 -->
                      <div
                        v-if="!getCardPortrait(item).ability_dimensions?.length && !getCardPortrait(item).ai_suggestions?.length"
                        class="wcp-block wcp-block--full"
                      >
                        <p style="margin:0;font-size:13px;color:var(--text-muted)">暂无详细画像数据，点击"完整画像"查看。</p>
                      </div>
                    </div>
                  </template>
                  <div v-else class="wc-expand-empty">暂无画像数据</div>
                </div>
              </div>
            </div>

            <InfoState
              v-else
              title="当前筛选下暂无预警"
              description="可以切换课程或知识点范围，查看其他学生的风险分布。"
            />
          </div>
        </PanelCard>

        <!-- 右：热区 + 处置建议 -->
        <div class="panel-right-col">
          <PanelCard title="班级知识热区" subtitle="学生 × 知识点风险分布。">
            <div
              v-if="dashboardView.studentRows.length && dashboardView.knowledgeColumns.length"
              class="warning-heatmap"
              :style="heatmapStyle"
            >
              <div class="warning-heatmap__row warning-heatmap__row--header">
                <div class="warning-heatmap__student warning-heatmap__student--header">学生</div>
                <div
                  v-for="column in dashboardView.knowledgeColumns"
                  :key="`header-${column.knowledgePoint}`"
                  class="warning-heatmap__cell warning-heatmap__cell--header"
                >
                  <strong>{{ column.knowledgePoint }}</strong>
                  <span>{{ column.warningCount }} 条</span>
                </div>
              </div>

              <div v-for="row in dashboardView.studentRows.slice(0, 8)" :key="row.studentId" class="warning-heatmap__row">
                <div class="warning-heatmap__student">
                  <strong>{{ row.student }}</strong>
                  <span>{{ row.coursesLabel || '未分类课程' }}</span>
                  <span class="tone-pill" :class="toneClass(row.levelTone)">{{ row.activeWarningCount }} 条预警</span>
                </div>

                <div
                  v-for="cell in row.cells"
                  :key="`${row.studentId}-${cell.knowledgePoint}`"
                  class="warning-heatmap__cell"
                  :class="cell.tone === 'muted' ? 'warning-heatmap__cell--muted' : `warning-heatmap__cell--${cell.tone}`"
                >
                  <strong>{{ cell.label }}</strong>
                  <span>{{ cell.subtitle }}</span>
                </div>
              </div>
            </div>

            <InfoState
              v-else
              title="暂无可视化热区"
              description="当前筛选条件下没有可用于绘制热区的学生知识点风险。"
            />
          </PanelCard>

          <PanelCard title="处置建议" subtitle="结合知识热区和重点学生，生成可执行跟进动作。">
            <!-- 班级薄弱知识点速览 -->
            <div v-if="dashboardView.topKnowledgePoints.length" class="side-section">
              <div class="side-section__label">班级薄弱知识点</div>
              <div
                v-for="kpItem in dashboardView.topKnowledgePoints.slice(0, 3)"
                :key="kpItem.knowledgePoint"
                class="kp-insight-row"
              >
                <div class="kpi-left">
                  <span class="kpi-dot"></span>
                  <span class="kpi-name">{{ kpItem.knowledgePoint }}</span>
                </div>
                <div class="kpi-right">
                  <span class="kpi-meta">{{ kpItem.studentCount }} 人</span>
                  <span class="kpi-gap">缺口 {{ kpItem.averageGapPercent }}%</span>
                </div>
              </div>
            </div>

            <!-- 行动建议列表 -->
            <div v-if="actionFeed.length" class="action-list">
              <div
                v-for="(actionItem, idx) in actionFeed"
                :key="`${actionItem.title}-${idx}`"
                class="action-item"
              >
                <span class="action-idx">{{ idx + 1 }}</span>
                <div class="action-body">
                  <span class="action-title">{{ actionItem.title }}</span>
                  <p class="action-desc">{{ actionItem.description }}</p>
                </div>
              </div>
            </div>

            <InfoState
              v-else
              title="暂无处置建议"
              description="当前没有足够的预警数据来生成班级级别的处置建议。"
            />
          </PanelCard>
        </div>
      </div>
    </template>

    <!-- ════════════════════════════════════════════════════════
         TAB: 教学决策
    ════════════════════════════════════════════════════════ -->
    <template v-else-if="activeTab === 'decision'">
      <div class="decision-filter-bar">
        <label class="decision-filter-field">
          <span class="decision-filter-label">科目</span>
          <input v-model="decisionSubject" type="text" class="input-field decision-filter-input" placeholder="输入科目（留空=全部）" />
        </label>
        <label class="decision-filter-field">
          <span class="decision-filter-label">时间范围</span>
          <div class="decision-days-pills">
            <button
              v-for="opt in decisionDaysOptions"
              :key="opt.value"
              type="button"
              class="decision-day-btn"
              :class="{ active: decisionDays === opt.value }"
              @click="decisionDays = opt.value"
            >
              {{ opt.label }}
            </button>
          </div>
        </label>
        <button type="button" class="btn-primary decision-refresh-btn" @click="loadDecisionSummary">
          刷新数据
        </button>
      </div>

      <div v-if="decisionLoading" class="decision-loading">
        <div class="decision-spinner"></div>
        <span>正在加载教学决策数据…</span>
      </div>

      <template v-else>
        <div class="metric-grid">
          <MetricCard v-for="m in decisionMetrics" :key="m.title" :icon="m.icon" :value="m.value" :label="m.title" :tone="m.tone" />
        </div>

        <div class="workspace-split decision-layout">
          <PanelCard title="共性错误列表" subtitle="班级高频错误模式汇总，按严重度排序。">
            <div v-if="decisionErrorPatterns.length" class="decision-error-table">
              <div class="det-header">
                <span>知识点</span>
                <span>错误类型</span>
                <span class="det-center">出现次数</span>
                <span class="det-center">严重度</span>
                <span class="det-center">影响学生数</span>
                <span>干预建议</span>
              </div>
              <div v-for="(pattern, idx) in decisionErrorPatterns" :key="idx" class="det-row">
                <span class="det-kp">{{ pattern.knowledge_point_name || pattern.knowledge_point || '—' }}</span>
                <span class="det-type">{{ pattern.error_type || '—' }}</span>
                <span class="det-center det-count">{{ pattern.occurrence_count ?? pattern.count ?? '—' }}</span>
                <span class="det-center">
                  <span class="severity-badge" :class="severityClass(pattern.severity)">
                    {{ severityLabel(pattern.severity) }}
                  </span>
                </span>
                <span class="det-center det-students">{{ pattern.affected_student_count ?? '—' }}</span>
                <span class="det-intervention">
                  <button v-if="pattern.intervention_suggestion" type="button" class="det-expand-btn" @click="toggleExpand(idx)">
                    {{ expandedPatterns.has(idx) ? '收起 ▲' : '查看 ▼' }}
                  </button>
                  <span v-else class="det-no-suggestion">—</span>
                  <div v-if="expandedPatterns.has(idx)" class="det-suggestion-box">
                    {{ pattern.intervention_suggestion }}
                  </div>
                </span>
              </div>
            </div>
            <InfoState v-else title="暂无共性错误数据" description="当前条件下未检测到高频共性错误模式，可调整科目或时间范围后重试。" />
          </PanelCard>

          <div class="workspace-stack">
            <PanelCard title="教学调整建议" subtitle="基于当前错误模式生成的针对性教学干预方向。">
              <div v-if="decisionAdjustments.length" class="decision-adjustments">
                <div v-for="(adj, idx) in decisionAdjustments" :key="idx" class="decision-adjustment-item">
                  <span class="adj-index">{{ idx + 1 }}</span>
                  <p class="adj-text">{{ adj }}</p>
                </div>
              </div>
              <InfoState v-else title="暂无教学调整建议" description="错误模式数据不足以生成调整建议，请扩大时间范围后重试。" />
            </PanelCard>

            <PanelCard v-if="decisionPriorityStudents.length" title="重点关注学生" subtitle="当前时间段内最需要教师跟进的学生列表。">
              <div class="priority-students">
                <div v-for="(stu, idx) in decisionPriorityStudents.slice(0, 8)" :key="stu.student_id || idx" class="priority-student-item">
                  <span class="ps-rank">{{ idx + 1 }}</span>
                  <div class="ps-body">
                    <span class="ps-name">{{ stu.student_name || stu.student_id || `学生 ${idx + 1}` }}</span>
                    <span v-if="stu.error_count" class="ps-meta">错误 {{ stu.error_count }} 次</span>
                  </div>
                  <router-link v-if="stu.student_id" :to="`/portrait/${stu.student_id}`" class="ps-link">查看画像</router-link>
                </div>
              </div>
            </PanelCard>
          </div>
        </div>
      </template>
    </template>

    <!-- ════════════════════════════════════════════════════════
         TAB: AI 助手 - RAG 班级问答
    ════════════════════════════════════════════════════════ -->
    <template v-else-if="activeTab === 'ai'">
      <div class="rag-layout">
        <!-- 左：快捷提问 + 班级摘要 -->
        <div class="rag-sidebar">
          <PanelCard title="快捷提问" subtitle="点击快速发送常见教学问题。">
            <div class="rag-quick-list">
              <button
                v-for="prompt in ragQuickPrompts"
                :key="prompt"
                type="button"
                class="rag-quick-btn"
                @click="sendRagMessage(prompt)"
              >
                {{ prompt }}
              </button>
            </div>
          </PanelCard>

          <PanelCard title="班级数据摘要" subtitle="RAG 回答基于以下实时数据。">
            <div class="class-summary">
              <div class="cs-row" v-for="card in warningData.stats" :key="card.title">
                <span class="cs-label">{{ card.title }}</span>
                <strong class="cs-val">{{ card.value }}</strong>
              </div>
              <div class="cs-divider"></div>
              <div class="cs-label" style="margin-bottom: 6px;">薄弱知识点 TOP 3</div>
              <div
                v-for="kp in dashboardView.topKnowledgePoints.slice(0, 3)"
                :key="kp.knowledgePoint"
                class="cs-kp-row"
              >
                <span class="cs-kp-name">{{ kp.knowledgePoint }}</span>
                <span class="cs-kp-gap">{{ kp.averageGapPercent }}%</span>
              </div>
              <InfoState
                v-if="!dashboardView.topKnowledgePoints.length"
                title="暂无知识点数据"
                description=""
              />
            </div>
          </PanelCard>
        </div>

        <!-- 右：对话区 -->
        <div class="rag-chat-panel">
          <div class="rag-chat-header">
            <span class="rag-chat-title">班级 AI 助手</span>
            <span class="rag-chat-subtitle">基于 RAG 检索，结合知识库与班级实时数据作答</span>
          </div>

          <!-- 消息列表 -->
          <div ref="ragScrollEl" class="rag-messages">
            <div v-if="!ragMessages.length" class="rag-empty">
              <div class="rag-empty-icon">—</div>
              <p>向 AI 助手提问，可结合知识库和班级预警数据获得精准建议。</p>
            </div>

            <div
              v-for="(msg, idx) in ragMessages"
              :key="idx"
              class="rag-msg"
              :class="`rag-msg--${msg.role}`"
            >
              <div class="rag-msg-bubble">
                <template v-if="msg.loading">
                  <span class="rag-typing-dot"></span>
                  <span class="rag-typing-dot"></span>
                  <span class="rag-typing-dot"></span>
                </template>
                <template v-else>{{ msg.content }}</template>
              </div>
            </div>
          </div>

          <!-- 输入区 -->
          <div class="rag-input-area">
            <textarea
              v-model="ragInput"
              class="rag-textarea"
              placeholder="输入问题，Enter 发送，Shift+Enter 换行…"
              rows="2"
              :disabled="ragSending"
              @keydown="handleRagKeydown"
            ></textarea>
            <button
              type="button"
              class="rag-send-btn"
              :disabled="ragSending || !ragInput.trim()"
              @click="sendRagMessage()"
            >
              {{ ragSending ? '…' : '发送' }}
            </button>
          </div>
        </div>
      </div>
    </template>
  </div>

  <!-- ════════════════════════════════════════════════════════
       右侧学生画像抽屉
  ════════════════════════════════════════════════════════ -->
  <Teleport to="body">
    <div v-if="drawerOpen" class="drawer-overlay" @click.self="closeDrawer">
      <div class="drawer-panel">
        <div class="drawer-header">
          <span class="drawer-title">学生画像</span>
          <button type="button" class="drawer-close" @click="closeDrawer">✕</button>
        </div>

        <div v-if="drawerLoading" class="drawer-loading">
          <div class="decision-spinner"></div>
          <span>加载画像数据中…</span>
        </div>

        <template v-else-if="drawerPortrait">
          <div class="drawer-body">
            <!-- 头部信息 -->
            <div class="dp-hero">
              <div class="dp-avatar">{{ (drawerPortrait.name || drawerStudentId || '?')[0].toUpperCase() }}</div>
              <div>
                <div class="dp-name">{{ drawerPortrait.name || drawerStudentId }}</div>
                <div class="dp-risk" :style="{ color: riskColor(drawerPortrait.risk) }">
                  {{ drawerPortrait.risk || '风险未评估' }}
                </div>
              </div>
              <div class="dp-score-block">
                <span class="dp-score-num">{{ drawerPortrait.overall?.score ?? '--' }}</span>
                <span class="dp-score-label">综合得分</span>
              </div>
            </div>

            <!-- 能力雷达（简易条形代替） -->
            <div class="dp-section">
              <div class="dp-section__title">能力维度</div>
              <div v-if="drawerRadar?.current?.values?.length" class="dp-radar-bars">
                <div
                  v-for="(indicator, i) in (drawerRadar.indicators || [])"
                  :key="indicator.name"
                  class="dp-radar-row"
                >
                  <span class="dp-radar-label">{{ indicator.name }}</span>
                  <div class="dp-radar-bar-bg">
                    <div
                      class="dp-radar-bar"
                      :style="radarBarStyle(drawerRadar.current.values[i], indicator.max)"
                    ></div>
                  </div>
                  <span class="dp-radar-val">{{ drawerRadar.current.values[i] }}</span>
                </div>
              </div>
              <div v-else-if="drawerPortrait.ability_dimensions?.length" class="dp-radar-bars">
                <div v-for="dim in drawerPortrait.ability_dimensions.slice(0, 5)" :key="dim.key" class="dp-radar-row">
                  <span class="dp-radar-label">{{ dim.name }}</span>
                  <div class="dp-radar-bar-bg">
                    <div class="dp-radar-bar" :style="dimensionBar(dim.score)"></div>
                  </div>
                  <span class="dp-radar-val">{{ dim.score }}</span>
                </div>
              </div>
            </div>

            <!-- 掌握度薄弱点 -->
            <div v-if="drawerPortrait.weak_points?.length" class="dp-section">
              <div class="dp-section__title">薄弱知识点</div>
              <div class="dp-weak-list">
                <div v-for="wp in drawerPortrait.weak_points.slice(0, 5)" :key="wp.knowledge_point" class="dp-weak-row">
                  <span class="dp-weak-name">{{ wp.knowledge_point }}</span>
                  <div class="dp-weak-bar-bg">
                    <div
                      class="dp-weak-bar"
                      :style="{ width: wp.current_mastery_percent + '%' }"
                    ></div>
                  </div>
                  <span class="dp-weak-pct">{{ wp.current_mastery_percent }}%</span>
                </div>
              </div>
            </div>

            <!-- 7日预测 -->
            <div v-if="drawerPortrait.analytics?.prediction" class="dp-section">
              <div class="dp-section__title">7 日预测</div>
              <div class="dp-predict-grid">
                <div class="dp-predict-card">
                  <span class="dp-predict-label">掌握度预测</span>
                  <span class="dp-predict-val">
                    {{ Math.round((drawerPortrait.analytics.prediction.predicted_mastery_7d || 0) * 100) }}%
                  </span>
                </div>
                <div class="dp-predict-card">
                  <span class="dp-predict-label">预测风险</span>
                  <span
                    class="dp-predict-val"
                    :style="{ color: riskColor(drawerPortrait.analytics.prediction.predicted_risk_level_7d) }"
                  >{{ drawerPortrait.analytics.prediction.predicted_risk_level_7d || '--' }}</span>
                </div>
                <div class="dp-predict-card">
                  <span class="dp-predict-label">干预紧迫度</span>
                  <span class="dp-predict-val">{{ drawerPortrait.analytics.prediction.intervention_urgency || '--' }}</span>
                </div>
              </div>
              <p v-if="drawerPortrait.analytics.prediction.narrative" class="dp-narrative">
                {{ drawerPortrait.analytics.prediction.narrative }}
              </p>
            </div>

            <!-- AI 建议 -->
            <div v-if="drawerPortrait.ai_suggestions?.length" class="dp-section">
              <div class="dp-section__title">AI 处置建议</div>
              <ul class="dp-suggestions">
                <li v-for="(sug, si) in drawerPortrait.ai_suggestions.slice(0, 5)" :key="si">{{ sug }}</li>
              </ul>
            </div>

            <!-- 推荐动作 -->
            <div v-if="drawerPortrait.recommended_actions?.length" class="dp-section">
              <div class="dp-section__title">推荐动作</div>
              <ul class="dp-suggestions">
                <li v-for="(act, ai) in drawerPortrait.recommended_actions.slice(0, 4)" :key="ai">{{ act }}</li>
              </ul>
            </div>

            <!-- 链接到完整页 -->
            <div class="dp-footer">
              <router-link :to="`/portrait/${drawerStudentId}`" class="dp-full-link" @click="closeDrawer">
                查看完整学生画像 →
              </router-link>
            </div>
          </div>
        </template>

        <div v-else class="drawer-loading"><span>暂无画像数据</span></div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
/* ── 布局 ──────────────────────────────────────────────── */
.warning-layout {
  align-items: start;
  grid-template-columns: 260px minmax(0, 1fr) 300px;
}

.panel-right-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* ── 筛选面板 ───────────────────────────────────────────── */
.filter-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.warning-field {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.warning-field--wide { grid-column: 1 / -1; }

.warning-field__label {
  color: var(--text-muted);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.warning-select { appearance: none; cursor: pointer; }

.filter-overview {
  display: flex;
  border: 1px solid var(--premium-border, rgba(15,118,110,0.12));
  border-radius: var(--r-md, 8px);
  overflow: hidden;
}

.fo-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 10px 6px;
  border-right: 1px solid var(--premium-border, rgba(15,118,110,0.12));
}
.fo-item:last-child { border-right: none; }
.fo-value { font-size: 18px; font-weight: 700; color: var(--text-primary); }
.fo-label { font-size: 10px; color: var(--text-muted); text-align: center; line-height: 1.3; }

/* ── 预警卡 ─────────────────────────────────────────────── */
.warning-card-clean {
  background: var(--bg-card, #fff);
  border: 1px solid var(--border-color, #e8e8e8);
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  cursor: pointer;
  transition: box-shadow 0.15s, border-color 0.15s;
}
.warning-card-clean:hover { box-shadow: 0 2px 12px rgba(0,0,0,0.07); }
.wc-expanded { border-color: rgba(15,118,110,0.25); border-bottom-left-radius: 0; border-bottom-right-radius: 0; }

.wc-header { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.wc-header__left { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.wc-header__right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }

.wc-level-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.dot-high   { background: #f56c6c; }
.dot-medium { background: #e6a23c; }
.dot-low    { background: #67c23a; }

.wc-name { font-weight: 600; font-size: 14px; color: var(--text-primary, #1a1a1a); }

.wc-level-text { font-size: 12px; font-weight: 500; padding: 1px 6px; border-radius: 4px; }
.text-high   { color: #f56c6c; background: #fff0f0; }
.text-medium { color: #e6a23c; background: #fff8ed; }
.text-low    { color: #67c23a; background: #f0fff0; }

.wc-course { font-size: 12px; color: var(--text-secondary, #888); background: var(--bg-muted, #f5f5f5); padding: 1px 8px; border-radius: 4px; }
.wc-date { font-size: 12px; color: var(--text-tertiary, #aaa); }
.wc-expand-icon { font-size: 10px; color: var(--text-muted); }

.wc-status { font-size: 11px; padding: 2px 8px; border-radius: 10px; font-weight: 500; }
.wc-status--active { background: #fff0f0; color: #f56c6c; }
.wc-status--done   { background: #f0fff0; color: #67c23a; }

.wc-desc {
  margin: 0; font-size: 13px; color: var(--text-secondary, #666); line-height: 1.5;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}

.wc-kp-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.wc-kp-label { font-size: 11px; color: var(--text-tertiary, #aaa); flex-shrink: 0; }
.wc-kp-tag { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; background: #f0f4ff; color: #4a6cf7; padding: 2px 8px; border-radius: 4px; }
.wc-kp-tag em { font-style: normal; font-size: 11px; opacity: 0.75; }
.wc-kp-more { font-size: 11px; color: var(--text-tertiary, #aaa); }

.wc-actions { display: flex; gap: 6px; padding-top: 4px; }
.wc-btn { font-size: 12px; padding: 4px 12px; border-radius: 6px; border: none; cursor: pointer; font-weight: 500; text-decoration: none; display: inline-flex; align-items: center; transition: opacity 0.15s; }
.wc-btn:hover { opacity: 0.8; }
.wc-btn--ghost { background: var(--bg-muted, #f5f5f5); color: var(--text-secondary, #555); }
.wc-btn--primary { background: var(--color-primary, #4a6cf7); color: #fff; margin-left: auto; }
.wc-btn--portrait { background: rgba(15,118,110,0.10); color: var(--color-primary, #0f766e); font-weight: 600; }

/* ── 展开画像区 ─────────────────────────────────────────── */
.wc-portrait-expand {
  border: 1px solid rgba(15,118,110,0.25);
  border-top: none;
  border-bottom-left-radius: 10px;
  border-bottom-right-radius: 10px;
  padding: 16px;
  background: rgba(15,118,110,0.02);
  margin-bottom: 8px;
}

.wc-expand-loading, .wc-expand-empty {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-muted);
  padding: 8px 0;
}

.mini-spinner {
  display: inline-block;
  width: 14px;
  height: 14px;
  border: 2px solid rgba(15,118,110,0.2);
  border-top-color: var(--color-primary, #0f766e);
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

.wcp-grid {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 12px;
}

.wcp-block {
  background: var(--bg-card, #fff);
  border: 1px solid var(--premium-border, rgba(15,118,110,0.10));
  border-radius: 8px;
  padding: 12px 14px;
}

.wcp-block--wide { grid-column: 1 / -1; }
.wcp-block--full { grid-column: 1 / -1; }

.wcp-block__label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-muted);
  margin-bottom: 8px;
}

.wcp-score-row { display: flex; align-items: center; gap: 10px; }
.wcp-score-num { font-size: 32px; font-weight: 800; line-height: 1; }
.wcp-risk-badge { font-size: 12px; font-weight: 600; }
.wcp-sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }

.wcp-dims { display: flex; flex-direction: column; gap: 6px; }
.wcp-dim-row { display: flex; align-items: center; gap: 8px; }
.wcp-dim-name { font-size: 12px; color: var(--text-secondary); width: 60px; flex-shrink: 0; }
.wcp-dim-bar-bg { flex: 1; height: 6px; background: rgba(15,118,110,0.08); border-radius: 3px; overflow: hidden; }
.wcp-dim-bar { height: 100%; background: var(--color-primary, #0f766e); border-radius: 3px; transition: width 0.4s; }
.wcp-dim-val { font-size: 12px; font-weight: 600; color: var(--text-primary); width: 28px; text-align: right; }

.wcp-predict { display: flex; flex-direction: column; gap: 6px; }
.wcp-predict-item { display: flex; justify-content: space-between; }
.wcp-predict-label { font-size: 12px; color: var(--text-secondary); }
.wcp-predict-val { font-size: 13px; font-weight: 700; color: var(--text-primary); }
.wcp-predict-narrative { margin: 6px 0 0; font-size: 12px; color: var(--text-secondary); line-height: 1.55; }

.wcp-suggestions { margin: 0; padding: 0 0 0 16px; display: flex; flex-direction: column; gap: 4px; }
.wcp-suggestion-item { font-size: 12px; color: var(--text-secondary); line-height: 1.5; }

/* ── 处置建议面板 ────────────────────────────────────────── */
.side-section { margin-bottom: 16px; }
.side-section__label { font-size: 11px; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; color: var(--text-muted); margin-bottom: 8px; }

.kp-insight-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 7px 0; border-bottom: 1px solid var(--premium-border, rgba(15,118,110,0.08)); }
.kp-insight-row:last-child { border-bottom: none; }
.kpi-left { display: flex; align-items: center; gap: 7px; min-width: 0; }
.kpi-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--color-primary, #0f766e); flex-shrink: 0; }
.kpi-name { font-size: 13px; font-weight: 500; color: var(--text-primary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kpi-right { display: flex; flex-direction: column; align-items: flex-end; flex-shrink: 0; }
.kpi-meta { font-size: 11px; color: var(--text-secondary); }
.kpi-gap { font-size: 11px; color: #e6a23c; font-weight: 600; }

.action-list { display: flex; flex-direction: column; gap: 10px; }
.action-item { display: flex; gap: 10px; align-items: flex-start; }
.action-idx { flex-shrink: 0; width: 20px; height: 20px; display: flex; align-items: center; justify-content: center; border-radius: 50%; background: rgba(15,118,110,0.10); color: var(--color-primary, #0f766e); font-size: 10px; font-weight: 800; margin-top: 2px; }
.action-body { flex: 1; min-width: 0; }
.action-title { display: block; font-size: 12px; font-weight: 600; color: var(--text-primary); margin-bottom: 2px; }
.action-desc { margin: 0; font-size: 12px; line-height: 1.55; color: var(--text-secondary); }

/* ── 热区 ───────────────────────────────────────────────── */
.warning-heatmap { display: flex; flex-direction: column; gap: 10px; overflow-x: auto; }
.warning-heatmap__row { display: grid; gap: 10px; grid-template-columns: minmax(170px, 1.4fr) repeat(var(--heatmap-columns), minmax(94px, 1fr)); min-width: 100%; }
.warning-heatmap__student, .warning-heatmap__cell { background: rgba(15,23,42,0.02); border: 1px solid var(--premium-border); border-radius: var(--r-md); display: flex; flex-direction: column; gap: 6px; justify-content: center; min-height: 86px; padding: 12px; }
.warning-heatmap__student strong, .warning-heatmap__cell strong { color: var(--text-primary); font-size: 14px; }
.warning-heatmap__student span, .warning-heatmap__cell span { color: var(--text-secondary); font-size: 12px; line-height: 1.4; }
.warning-heatmap__row--header .warning-heatmap__student, .warning-heatmap__cell--header { background: rgba(15,118,110,0.06); border-color: rgba(15,118,110,0.12); min-height: auto; }
.warning-heatmap__student--header { color: var(--text-muted); font-size: 12px; font-weight: 600; justify-content: center; letter-spacing: 0.04em; text-transform: uppercase; }
.warning-heatmap__cell--danger  { background: rgba(244,63,94,0.08);  border-color: rgba(244,63,94,0.16);  }
.warning-heatmap__cell--warning { background: rgba(245,158,11,0.08); border-color: rgba(245,158,11,0.16); }
.warning-heatmap__cell--info    { background: rgba(14,165,233,0.08); border-color: rgba(14,165,233,0.16); }
.warning-heatmap__cell--muted   { background: rgba(15,23,42,0.02);   border-style: dashed; }

/* ── Tab 条 ─────────────────────────────────────────────── */
.cockpit-tabs { display: flex; gap: 4px; padding: 0 0 20px; }
.cockpit-tab { display: inline-flex; align-items: center; gap: 6px; padding: 8px 20px; font-size: 13px; font-weight: 600; font-family: inherit; border-radius: var(--r-lg, 10px); border: 1px solid var(--premium-border, rgba(15,118,110,0.14)); background: rgba(15,23,42,0.02); color: var(--text-secondary); cursor: pointer; transition: background 0.15s, color 0.15s, border-color 0.15s; }
.cockpit-tab:hover { background: rgba(15,118,110,0.06); color: var(--text-primary); }
.cockpit-tab.active { background: rgba(15,118,110,0.10); border-color: rgba(15,118,110,0.22); color: var(--color-primary, #0f766e); }

/* ── 教学决策 ───────────────────────────────────────────── */
.decision-filter-bar { display: flex; align-items: flex-end; gap: 16px; flex-wrap: wrap; padding: 0 0 20px; }
.decision-filter-field { display: flex; flex-direction: column; gap: 6px; }
.decision-filter-label { color: var(--text-muted); font-size: 11px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; }
.decision-filter-input { min-width: 200px; }
.decision-days-pills { display: flex; gap: 4px; }
.decision-day-btn { padding: 6px 14px; font-size: 12px; font-family: inherit; font-weight: 500; border-radius: var(--r-md, 8px); border: 1px solid var(--premium-border, rgba(15,118,110,0.14)); background: transparent; color: var(--text-secondary); cursor: pointer; transition: background 0.13s, color 0.13s; }
.decision-day-btn:hover { background: rgba(15,118,110,0.06); }
.decision-day-btn.active { background: rgba(15,118,110,0.12); border-color: rgba(15,118,110,0.24); color: var(--color-primary, #0f766e); font-weight: 700; }
.decision-refresh-btn { align-self: flex-end; }

.decision-loading { display: flex; align-items: center; gap: 10px; padding: 32px; color: var(--text-muted); font-size: 13px; }
.decision-spinner { width: 18px; height: 18px; border: 2px solid var(--premium-border, rgba(15,118,110,0.2)); border-top-color: var(--color-primary, #0f766e); border-radius: 50%; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.decision-layout { align-items: start; grid-template-columns: minmax(0, 1.6fr) 380px; }
@media (max-width: 1100px) { .decision-layout { grid-template-columns: 1fr; } }

.decision-error-table { display: flex; flex-direction: column; border: 1px solid var(--premium-border, rgba(15,118,110,0.12)); border-radius: var(--r-md, 8px); overflow: hidden; }
.det-header, .det-row { display: grid; grid-template-columns: 2fr 1.5fr 80px 70px 80px 1.5fr; padding: 10px 14px; font-size: 13px; align-items: start; }
.det-header { background: rgba(15,118,110,0.06); border-bottom: 1px solid var(--premium-border, rgba(15,118,110,0.12)); font-size: 11px; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; color: var(--text-muted); }
.det-row { border-bottom: 1px solid var(--premium-border, rgba(15,118,110,0.08)); transition: background 0.12s; }
.det-row:last-child { border-bottom: none; }
.det-row:hover { background: rgba(15,118,110,0.03); }
.det-center { text-align: center; display: flex; align-items: center; justify-content: center; }
.det-kp { color: var(--text-primary); font-weight: 600; line-height: 1.4; }
.det-type { color: var(--text-secondary); line-height: 1.4; }
.det-count { font-weight: 700; color: var(--text-primary); font-variant-numeric: tabular-nums; }
.det-students { color: var(--text-secondary); font-variant-numeric: tabular-nums; }

.severity-badge { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 11px; font-weight: 700; }
.severity-high   { background: rgba(244,63,94,0.12);   color: #e11d48; border: 1px solid rgba(244,63,94,0.18);   }
.severity-medium { background: rgba(245,158,11,0.12);  color: #d97706; border: 1px solid rgba(245,158,11,0.18);  }
.severity-low    { background: rgba(16,185,129,0.10);  color: #059669; border: 1px solid rgba(16,185,129,0.16);  }

.det-intervention { display: flex; flex-direction: column; gap: 6px; }
.det-expand-btn { font-size: 11px; font-family: inherit; color: var(--color-primary, #0f766e); background: none; border: none; cursor: pointer; padding: 2px 0; text-align: left; font-weight: 600; }
.det-expand-btn:hover { opacity: 0.8; }
.det-no-suggestion { color: var(--text-muted); }
.det-suggestion-box { font-size: 12px; line-height: 1.55; color: var(--text-secondary); background: rgba(15,118,110,0.05); border: 1px solid rgba(15,118,110,0.10); border-radius: var(--r-sm, 6px); padding: 8px 10px; margin-top: 2px; }

.decision-adjustments { display: flex; flex-direction: column; gap: 12px; }
.decision-adjustment-item { display: flex; gap: 12px; align-items: flex-start; }
.adj-index { flex-shrink: 0; width: 24px; height: 24px; display: flex; align-items: center; justify-content: center; border-radius: 50%; background: rgba(15,118,110,0.10); color: var(--color-primary, #0f766e); font-size: 11px; font-weight: 800; margin-top: 1px; }
.adj-text { margin: 0; font-size: 13px; line-height: 1.6; color: var(--text-secondary); }

.priority-students { display: flex; flex-direction: column; gap: 8px; }
.priority-student-item { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: var(--r-md, 8px); border: 1px solid var(--premium-border, rgba(15,118,110,0.10)); background: rgba(15,23,42,0.02); transition: background 0.12s; }
.priority-student-item:hover { background: rgba(15,118,110,0.04); }
.ps-rank { flex-shrink: 0; width: 22px; height: 22px; display: flex; align-items: center; justify-content: center; border-radius: 50%; background: rgba(245,158,11,0.12); color: #d97706; font-size: 11px; font-weight: 800; }
.ps-body { flex: 1; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.ps-name { font-size: 13px; font-weight: 600; color: var(--text-primary); }
.ps-meta { font-size: 11px; color: var(--text-muted); }
.ps-link { flex-shrink: 0; font-size: 11px; color: var(--color-primary, #0f766e); text-decoration: none; font-weight: 600; }
.ps-link:hover { opacity: 0.8; }

/* ── AI 助手 Tab ─────────────────────────────────────────── */
.rag-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
  height: calc(100vh - 280px);
  min-height: 500px;
}

.rag-sidebar {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.rag-quick-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rag-quick-btn {
  text-align: left;
  padding: 9px 12px;
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  color: var(--text-secondary);
  background: rgba(15,23,42,0.02);
  border: 1px solid var(--premium-border, rgba(15,118,110,0.12));
  border-radius: var(--r-md, 8px);
  cursor: pointer;
  transition: background 0.13s, color 0.13s;
  line-height: 1.4;
}
.rag-quick-btn:hover { background: rgba(15,118,110,0.06); color: var(--color-primary, #0f766e); border-color: rgba(15,118,110,0.20); }

.class-summary { display: flex; flex-direction: column; gap: 4px; }
.cs-row { display: flex; justify-content: space-between; align-items: center; padding: 5px 0; }
.cs-label { font-size: 12px; color: var(--text-secondary); }
.cs-val { font-size: 14px; font-weight: 700; color: var(--text-primary); }
.cs-divider { border-top: 1px solid var(--premium-border, rgba(15,118,110,0.10)); margin: 6px 0; }
.cs-kp-row { display: flex; justify-content: space-between; align-items: center; padding: 3px 0; }
.cs-kp-name { font-size: 12px; color: var(--text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 160px; }
.cs-kp-gap { font-size: 12px; font-weight: 600; color: #e6a23c; }

.rag-chat-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg-card, #fff);
  border: 1px solid var(--premium-border, rgba(15,118,110,0.12));
  border-radius: var(--r-lg, 12px);
  overflow: hidden;
}

.rag-chat-header {
  padding: 16px 20px;
  border-bottom: 1px solid var(--premium-border, rgba(15,118,110,0.10));
  background: rgba(15,118,110,0.03);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.rag-chat-title { font-size: 15px; font-weight: 700; color: var(--text-primary); }
.rag-chat-subtitle { font-size: 12px; color: var(--text-muted); }

.rag-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.rag-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--text-muted);
  font-size: 13px;
  text-align: center;
  padding: 40px;
}
.rag-empty-icon { font-size: 36px; }

.rag-msg { display: flex; }
.rag-msg--user { justify-content: flex-end; }
.rag-msg--assistant { justify-content: flex-start; }

.rag-msg-bubble {
  max-width: 78%;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
}
.rag-msg--user .rag-msg-bubble { background: var(--color-primary, #0f766e); color: #fff; border-bottom-right-radius: 4px; }
.rag-msg--assistant .rag-msg-bubble { background: rgba(15,23,42,0.04); color: var(--text-primary); border-bottom-left-radius: 4px; border: 1px solid var(--premium-border, rgba(15,118,110,0.10)); }

.rag-typing-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--text-muted);
  margin: 0 2px;
  animation: typing-bounce 1.2s ease-in-out infinite;
}
.rag-typing-dot:nth-child(2) { animation-delay: 0.2s; }
.rag-typing-dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes typing-bounce { 0%,80%,100% { transform: translateY(0); opacity: 0.5; } 40% { transform: translateY(-6px); opacity: 1; } }

.rag-input-area {
  display: flex;
  gap: 10px;
  padding: 14px 16px;
  border-top: 1px solid var(--premium-border, rgba(15,118,110,0.10));
  background: rgba(15,23,42,0.01);
}
.rag-textarea {
  flex: 1;
  padding: 10px 12px;
  font-size: 13px;
  font-family: inherit;
  border: 1px solid var(--premium-border, rgba(15,118,110,0.15));
  border-radius: var(--r-md, 8px);
  resize: none;
  outline: none;
  background: var(--bg-card, #fff);
  color: var(--text-primary);
  transition: border-color 0.15s;
}
.rag-textarea:focus { border-color: var(--color-primary, #0f766e); }
.rag-textarea:disabled { opacity: 0.5; }

.rag-send-btn {
  padding: 0 20px;
  font-size: 13px;
  font-family: inherit;
  font-weight: 600;
  background: var(--color-primary, #0f766e);
  color: #fff;
  border: none;
  border-radius: var(--r-md, 8px);
  cursor: pointer;
  transition: opacity 0.15s;
  align-self: flex-end;
  height: 38px;
}
.rag-send-btn:hover:not(:disabled) { opacity: 0.85; }
.rag-send-btn:disabled { opacity: 0.4; cursor: not-allowed; }

/* ── 右侧学生画像抽屉 ────────────────────────────────────── */
.drawer-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.35);
  z-index: 1000;
  display: flex;
  justify-content: flex-end;
}

.drawer-panel {
  width: 440px;
  max-width: 92vw;
  height: 100%;
  background: var(--bg-page, #f8f9fa);
  display: flex;
  flex-direction: column;
  box-shadow: -4px 0 32px rgba(0,0,0,0.12);
  animation: slideInRight 0.22s ease;
}

@keyframes slideInRight {
  from { transform: translateX(100%); }
  to   { transform: translateX(0); }
}

.drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 20px;
  border-bottom: 1px solid var(--premium-border, rgba(15,118,110,0.12));
  background: var(--bg-card, #fff);
  flex-shrink: 0;
}

.drawer-title { font-size: 16px; font-weight: 700; color: var(--text-primary); }
.drawer-close { background: none; border: none; cursor: pointer; font-size: 18px; color: var(--text-muted); padding: 4px 8px; border-radius: 6px; transition: background 0.13s; }
.drawer-close:hover { background: rgba(0,0,0,0.06); }

.drawer-loading { display: flex; align-items: center; justify-content: center; gap: 10px; flex: 1; color: var(--text-muted); font-size: 13px; }

.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 0;
}

.dp-hero {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  background: var(--bg-card, #fff);
  border-radius: var(--r-lg, 12px);
  border: 1px solid var(--premium-border, rgba(15,118,110,0.10));
  margin-bottom: 16px;
}

.dp-avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: rgba(15,118,110,0.12);
  color: var(--color-primary, #0f766e);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 800;
  flex-shrink: 0;
}

.dp-name { font-size: 16px; font-weight: 700; color: var(--text-primary); }
.dp-risk { font-size: 13px; font-weight: 600; margin-top: 2px; }

.dp-score-block {
  margin-left: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  flex-shrink: 0;
}
.dp-score-num { font-size: 28px; font-weight: 800; color: var(--text-primary); line-height: 1; }
.dp-score-label { font-size: 11px; color: var(--text-muted); margin-top: 2px; }

.dp-section {
  background: var(--bg-card, #fff);
  border: 1px solid var(--premium-border, rgba(15,118,110,0.10));
  border-radius: var(--r-lg, 12px);
  padding: 14px 16px;
  margin-bottom: 12px;
}

.dp-section__title {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-muted);
  margin-bottom: 10px;
}

.dp-radar-bars { display: flex; flex-direction: column; gap: 8px; }
.dp-radar-row { display: flex; align-items: center; gap: 8px; }
.dp-radar-label { font-size: 12px; color: var(--text-secondary); width: 64px; flex-shrink: 0; }
.dp-radar-bar-bg { flex: 1; height: 7px; background: rgba(15,118,110,0.08); border-radius: 4px; overflow: hidden; }
.dp-radar-bar { height: 100%; background: var(--color-primary, #0f766e); border-radius: 4px; transition: width 0.5s; }
.dp-radar-val { font-size: 12px; font-weight: 600; color: var(--text-primary); width: 28px; text-align: right; }

.dp-weak-list { display: flex; flex-direction: column; gap: 8px; }
.dp-weak-row { display: flex; align-items: center; gap: 8px; }
.dp-weak-name { font-size: 12px; color: var(--text-secondary); width: 100px; flex-shrink: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dp-weak-bar-bg { flex: 1; height: 7px; background: rgba(244,63,94,0.10); border-radius: 4px; overflow: hidden; }
.dp-weak-bar { height: 100%; background: #f56c6c; border-radius: 4px; transition: width 0.5s; }
.dp-weak-pct { font-size: 12px; font-weight: 600; color: #f56c6c; width: 34px; text-align: right; }

.dp-predict-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 10px; }
.dp-predict-card { background: rgba(15,23,42,0.02); border: 1px solid var(--premium-border, rgba(15,118,110,0.08)); border-radius: 8px; padding: 10px; display: flex; flex-direction: column; align-items: center; gap: 4px; }
.dp-predict-label { font-size: 11px; color: var(--text-muted); text-align: center; }
.dp-predict-val { font-size: 16px; font-weight: 700; color: var(--text-primary); }
.dp-narrative { margin: 0; font-size: 12px; line-height: 1.6; color: var(--text-secondary); }

.dp-suggestions { margin: 0; padding: 0 0 0 16px; display: flex; flex-direction: column; gap: 6px; }
.dp-suggestions li { font-size: 13px; color: var(--text-secondary); line-height: 1.55; }

.dp-footer { padding-top: 8px; text-align: center; }
.dp-full-link { font-size: 13px; color: var(--color-primary, #0f766e); text-decoration: none; font-weight: 600; }
.dp-full-link:hover { opacity: 0.8; }

/* ── 响应式 ─────────────────────────────────────────────── */
@media (max-width: 1280px) {
  .warning-layout {
    grid-template-columns: 240px minmax(0, 1fr);
  }
  .warning-layout > :last-child { grid-column: 1 / -1; }
  .rag-layout { grid-template-columns: 1fr; height: auto; }
  .rag-chat-panel { min-height: 500px; }
}

@media (max-width: 900px) {
  .warning-layout { grid-template-columns: 1fr; }
  .wcp-grid { grid-template-columns: 1fr; }
  .drawer-panel { width: 100%; }
}
</style>
