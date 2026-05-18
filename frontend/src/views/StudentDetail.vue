<template>
  <div class="workspace-page">
    <PageHero
      eyebrow="Student Insight"
      :title="`${portrait.name} · 学生画像详情`"
      description="把预警、批改结果和学习画像收敛到同一个学生视角，方便老师先复核，再决定是否推送学情报告到钉钉群。"
    />

    <div class="metric-grid">
      <MetricCard icon="chart" :value="`${portrait.mastery}%`" label="掌握度" tone="success" />
      <MetricCard icon="spark" :value="`${portrait.focus}%`" label="学习专注度" tone="info" />
      <MetricCard icon="alert" :value="portrait.risk" label="风险等级" tone="warning" />
      <MetricCard icon="file" :value="`${followUpCount} 项`" label="待跟进事项" hint="预警 / 薄弱点 / 练习" />
    </div>

    <div class="workspace-split">
      <div class="workspace-stack">
        <PanelCard title="学生画像" subtitle="补充老师需要的对比与干预说明。">
          <div class="workspace-grid columns-2">
            <div class="resource-item">
              <h4>优势</h4>
              <div class="chip-list">
                <span v-for="item in portrait.strengths" :key="item" class="chip">{{ item }}</span>
              </div>
            </div>
            <div class="resource-item">
              <h4>薄弱点</h4>
              <div class="chip-list">
                <span v-for="item in portrait.weaknesses" :key="item" class="chip">{{ item }}</span>
              </div>
            </div>
          </div>
          <div v-if="portrait.weakPoints?.length" class="timeline-list" style="margin-top: 16px;">
            <div v-for="item in portrait.weakPoints" :key="item.knowledge_point" class="timeline-item">
              <h4>{{ item.knowledge_point }}</h4>
              <p>来源：{{ item.latest_source || '近期批改结果' }}</p>
              <p>当前掌握度：{{ item.current_mastery_percent ?? Math.round((1 - (item.mastery_gap || 0)) * 100) }}% · 7 天预测：{{ item.predicted_mastery_7d ?? '--' }}%</p>
              <p>趋势：{{ item.mastery_trend || 'stable' }} · 置信度：{{ Math.round((item.prediction_confidence || 0) * 100) }}%</p>
              <p>掌握缺口：{{ toPercent(item.mastery_gap) }} · 遗忘衰减：{{ toPercent(1 - item.recency_factor) }}</p>
            </div>
          </div>
          <div v-if="portrait.knowledgePointPredictions?.length" class="timeline-list" style="margin-top: 16px;">
            <div
              v-for="item in portrait.knowledgePointPredictions.slice(0, 6)"
              :key="item.knowledge_point_id || item.knowledge_point"
              class="timeline-item"
            >
              <h4>{{ item.knowledge_point }}</h4>
              <p>当前掌握度：{{ item.current_mastery_percent ?? '--' }}% · 7 天预测：{{ item.predicted_mastery_7d ?? '--' }}%</p>
              <p>趋势：{{ item.mastery_trend || 'stable' }} · 置信度：{{ Math.round((item.prediction_confidence || 0) * 100) }}%</p>
            </div>
          </div>
        </PanelCard>

        <PanelCard title="班级对比与干预建议" subtitle="帮助老师快速决策下一步动作。">
          <div class="timeline-list">
            <div class="timeline-item">
              <h4>班级对比</h4>
              <p>{{ classComparisonText }}</p>
            </div>
            <div class="timeline-item">
              <h4>干预建议</h4>
              <p>{{ interventionText }}</p>
            </div>
            <div class="timeline-item">
              <h4>状态机摘要</h4>
              <p>掌握状态：{{ portrait.masteryState }} · 遗忘因子：{{ toPercent(portrait.forgettingFactor) }} · 证据支撑：{{ portrait.evidenceSupport }}</p>
            </div>
            <div v-if="portrait.nextActions?.length" class="timeline-item">
              <h4>系统建议</h4>
              <p>{{ portrait.nextActions.join(' ') }}</p>
            </div>
          </div>
        </PanelCard>

        <PanelCard title="学情预测与平台联动" subtitle="把评估趋势、作业诊断、预警和 MOOC 数据汇总到老师视角。">
          <div class="timeline-list">
            <div class="timeline-item">
              <h4>未来 7 天预测</h4>
              <p>掌握度：{{ portrait.prediction.predictedMastery7d ?? '--' }}% · 完成率：{{ portrait.prediction.predictedCompletion7d ?? '--' }}%</p>
              <p>风险等级：{{ portrait.prediction.predictedRiskLevel7d || '未评估' }} · 置信度：{{ Math.round((portrait.prediction.confidence || 0) * 100) }}%</p>
              <p>{{ portrait.prediction.narrative || '当前还没有足够的真实数据生成预测。' }}</p>
            </div>
            <div class="timeline-item">
              <h4>数据分析摘要</h4>
              <p>批改 {{ portrait.analytics.reviewCount }} 条 · 评估 {{ portrait.analytics.evaluationCount }} 条 · 预警 {{ portrait.analytics.warningCount }} 条</p>
              <p>最近得分：{{ portrait.analytics.latestScore ?? '--' }} · 平均得分：{{ portrait.analytics.averageScore ?? '--' }} · 趋势：{{ portrait.analytics.trendDirection }}</p>
            </div>
            <div class="timeline-item">
              <h4>平台联动状态</h4>
              <p>{{ portrait.platformLinks.hasMoocSync ? `MOOC 已同步 ${portrait.platformLinks.moocCourseCount} 门课程` : 'MOOC 暂无同步数据' }}</p>
              <p v-if="portrait.platformLinks.hasMoocSync">平均进度 {{ portrait.platformLinks.moocAverageProgress }}% · 平均成绩 {{ portrait.platformLinks.moocAverageScore }} 分</p>
              <p>{{ portrait.platformLinks.teacherReportReady ? '老师复核报告已生成' : '老师复核报告尚未生成' }}</p>
              <p v-if="portrait.platformLinks.teacherReportLastPushAt">最近钉钉推送：{{ portrait.platformLinks.teacherReportLastPushAt }}</p>
            </div>
          </div>
        </PanelCard>

        <PanelCard title="知识点掌握总览" subtitle="按知识点查看当前掌握度、7 天预测和历史走势。">
          <div v-if="knowledgePredictionRows.length" class="timeline-list">
            <div
              v-for="row in knowledgePredictionRows.slice(0, 10)"
              :key="row.id"
              class="timeline-item"
            >
              <h4>{{ row.knowledgePoint }}</h4>
              <p>当前掌握度 {{ row.currentMastery }}% · 7 天预测 {{ row.predictedMastery ?? '--' }}% · 趋势 {{ row.trend }}</p>
              <p>置信度 {{ row.confidence ?? '--' }}% · 证据 {{ row.sourceCount }}</p>
              <svg viewBox="0 0 92 26" preserveAspectRatio="none" style="width: 100%; height: 28px; color: #3b82f6;">
                <polyline
                  :points="buildSparklinePoints(row.historySeries)"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linejoin="round"
                  stroke-linecap="round"
                />
              </svg>
            </div>
          </div>
          <InfoState v-else title="暂无知识点掌握总览" description="掌握历史和知识点预测生成后，这里会显示完整列表。" />
        </PanelCard>
      </div>

      <div class="workspace-stack">
        <PanelCard title="最近批改与学情反馈" subtitle="复用现有批改结果，并在老师复核后决定是否推送到钉钉群。">
          <StudentReviewSummary
            :review="portrait.latestReview"
            :loading="portraitLoading"
            :error="portraitError"
          />

          <div v-if="portrait.teacherReport" class="timeline-list" style="margin-top: 16px;">
            <div class="timeline-item">
              <h4>{{ portrait.teacherReport.title }}</h4>
              <p>得分：{{ portrait.teacherReport.scoreText }} · 风险等级：{{ portrait.teacherReport.risk }}</p>
              <p>{{ portrait.teacherReport.summary }}</p>
            </div>
            <div v-if="portrait.teacherReport.weakPoints?.length" class="timeline-item">
              <h4>薄弱点摘要</h4>
              <p>{{ portrait.teacherReport.weakPoints.join('、') }}</p>
            </div>
            <div v-if="portrait.teacherReport.teacherActions?.length" class="timeline-item">
              <h4>老师建议</h4>
              <p>{{ portrait.teacherReport.teacherActions.join('；') }}</p>
            </div>
            <div class="timeline-item">
              <h4>推送说明</h4>
              <p>{{ portrait.teacherReport.pushGuidance }}</p>
              <p>推荐练习数：{{ portrait.teacherReport.recommendedExerciseCount }}</p>
              <p v-if="portrait.teacherReport.lastPush">
                最近推送：{{ portrait.teacherReport.lastPush.created_at }} · {{ portrait.teacherReport.lastPush.success ? '成功' : '失败' }}
              </p>
            </div>
          </div>

          <div class="chip-list" style="margin-top: 16px;">
            <button
              v-if="isTeacher"
              type="button"
              class="chip"
              :disabled="pushingReport || !portrait.teacherReport"
              @click="pushTeacherReport"
            >
              {{ pushingReport ? '推送中...' : '推送学情报告到钉钉群' }}
            </button>
            <span v-if="!portrait.teacherReport" class="chip chip-muted">暂无可推送的批改报告</span>
          </div>
        </PanelCard>

        <PanelCard title="近期记录" subtitle="串联画像、评估和预警。">
          <div class="timeline-list">
            <div v-for="item in portrait.progress" :key="item.label" class="timeline-item">
              <h4>{{ item.label }}</h4>
              <p>{{ item.value }}</p>
            </div>
          </div>
        </PanelCard>

        <PanelCard title="推荐练习" subtitle="根据最近批改结果自动给出补救练习。">
          <div v-if="portrait.recommendedExercises?.length" class="timeline-list">
            <div v-for="item in portrait.recommendedExercises" :key="item.exercise_id" class="timeline-item">
              <h4>{{ item.knowledge_point }}</h4>
              <p>{{ item.reason }}</p>
              <p v-if="item.question_blueprint">
                蓝图：{{ item.question_blueprint.bloom_level }} · {{ item.question_blueprint.exercise_type }} · {{ item.question_blueprint.evidence_source }}
              </p>
            </div>
          </div>
          <InfoState v-else title="暂无推荐练习" description="更多批改结果接入后，这里会出现针对性补救练习。" />
        </PanelCard>

        <PanelCard title="预警历史" subtitle="单个学生的风险来源与建议动作。">
          <div v-if="warnings.length" class="timeline-list">
            <div v-for="item in warnings" :key="item.warning_id" class="timeline-item">
              <h4>{{ levelText(item.level) }} · {{ item.trigger || '学习风险' }}</h4>
              <p>{{ item.description }}</p>
              <div v-if="item.evidence?.length" class="chip-list">
                <span v-for="evidence in item.evidence" :key="evidence.label + evidence.source" class="chip">
                  {{ evidence.label }} · {{ evidence.source }}
                </span>
              </div>
            </div>
          </div>
          <InfoState v-else title="暂无预警历史" description="当学习诊断判定为中高风险时，这里会记录风险来源和建议动作。" />
        </PanelCard>

        <PanelCard title="老师操作" subtitle="从详情页直接下发下一步动作。">
          <div class="chip-list">
            <router-link to="/warning" class="chip">回到预警中心</router-link>
            <router-link to="/evaluation" class="chip">查看评估概览</router-link>
            <router-link to="/exercise" class="chip">进入练习中心</router-link>
            <router-link to="/chat" class="chip">发起课程问答</router-link>
            <button type="button" class="chip" @click="generateRemedialPack">生成补救作业包</button>
            <button type="button" class="chip" @click="sendWarningNotice">发送预警通知</button>
          </div>
        </PanelCard>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'

import { evaluationApi, exerciseApi, portraitApi, warningApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { buildKnowledgePredictionRows } from '@/utils/knowledgePredictionViewModels.js'
import { summarizePortrait } from '@/utils/viewModels'
import InfoState from '@/components/ui/InfoState.vue'
import MetricCard from '@/components/ui/MetricCard.vue'
import PageHero from '@/components/ui/PageHero.vue'
import PanelCard from '@/components/ui/PanelCard.vue'
import StudentReviewSummary from '@/components/homework/StudentReviewSummary.vue'

const route = useRoute()
const authStore = useAuthStore()
const portrait = ref(summarizePortrait())
const warnings = ref([])
const followUpCount = ref(0)
const portraitLoading = ref(false)
const portraitError = ref('')
const pushingReport = ref(false)
const masteryHistoryItems = ref([])

const isTeacher = computed(() => ['teacher', 'admin'].includes(authStore.user?.role || ''))
const knowledgePredictionRows = computed(() =>
  buildKnowledgePredictionRows(portrait.value.knowledgePointPredictions, masteryHistoryItems.value),
)

const classComparisonText = computed(() => {
  if (!portrait.value.weakPoints?.length) {
    return '当前未识别到明显薄弱点，可以继续安排更高阶内容。'
  }
  return `当前最主要的待提升方向是 ${portrait.value.weakPoints[0].knowledge_point}，建议优先围绕该知识点开展班级对比与补救。`
})

const interventionText = computed(() => {
  const remedialCount = portrait.value.recommendedExercises?.length || 0
  if (!remedialCount) {
    return '先回看最近批改结果，再生成补救练习并跟踪下一次作业表现。'
  }
  return `建议先推送 ${remedialCount} 道补救练习，再观察下一次作业质量变化。`
})

function levelText(level) {
  if (level === 'high') return '高风险'
  if (level === 'low') return '低风险'
  return '中风险'
}

function toPercent(value) {
  const numeric = Number(value)
  if (Number.isNaN(numeric)) return '0%'
  return `${Math.round(numeric * 100)}%`
}

function buildSparklinePoints(arr = []) {
  if (!arr.length) return ''
  const width = 92
  const height = 26
  const min = Math.min(...arr)
  const max = Math.max(...arr)
  const range = max - min || 1
  return arr.map((value, index) => {
    const x = (index / Math.max(arr.length - 1, 1)) * width
    const y = height - ((value - min) / range) * (height - 4) - 2
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

async function generateRemedialPack() {
  const studentId = route.params.studentId
  try {
    const res = await exerciseApi.worksheet({
      student_id: studentId,
      count: 4,
      ...(portrait.value.latestReview?.course ? { course_name: portrait.value.latestReview.course } : {}),
    })
    const count = res?.data?.exercise_count || 0
    ElMessage.success(`已生成补救作业包，共 ${count} 道题`)
  } catch {
    ElMessage.error('补救作业包生成失败')
  }
}

async function sendWarningNotice() {
  const latestWarning = warnings.value[0]
  if (!latestWarning?.warning_id) {
    ElMessage.warning('当前没有可发送的预警记录')
    return
  }
  try {
    await warningApi.notify(route.params.studentId, latestWarning.warning_id, 'dingtalk')
    ElMessage.success('预警通知已发送')
  } catch {
    ElMessage.error('预警通知发送失败')
  }
}

async function pushTeacherReport() {
  const studentId = route.params.studentId
  if (!portrait.value.teacherReport) {
    ElMessage.warning('当前还没有可推送的学情报告')
    return
  }

  pushingReport.value = true
  try {
    await portraitApi.pushTeacherReport(studentId)
    ElMessage.success('学情报告已推送到钉钉群')
    await loadStudentDetail()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '学情报告推送失败')
  } finally {
    pushingReport.value = false
  }
}

async function loadStudentDetail() {
  const studentId = route.params.studentId
  portraitLoading.value = true
  portraitError.value = ''

  try {
    const [detailRes, strengthsRes, weaknessesRes, progressRes, recommendationsRes, warningRes, masteryHistoryRes] = await Promise.all([
      portraitApi.get(studentId),
      portraitApi.strengths(studentId),
      portraitApi.weaknesses(studentId),
      portraitApi.progress(studentId),
      exerciseApi.recommendations(studentId),
      warningApi.studentWarnings(studentId),
      evaluationApi.masteryHistory(studentId, { limit: 200 }),
    ])

    portrait.value = summarizePortrait(detailRes?.data, {
      strengths: strengthsRes?.data,
      weaknesses: weaknessesRes?.data,
      progress: progressRes?.data,
      recommendations: recommendationsRes?.data,
    })
    warnings.value = warningRes?.data?.warnings || []
    masteryHistoryItems.value = masteryHistoryRes?.data?.items || []
    followUpCount.value =
      (portrait.value.weakPoints?.length || 0) +
      warnings.value.length +
      (portrait.value.recommendedExercises?.length || 0)
  } catch {
    portrait.value = summarizePortrait({ name: `学生 ${studentId || ''}` })
    warnings.value = []
    masteryHistoryItems.value = []
    followUpCount.value = 0
    portraitError.value = '学生画像加载失败，请稍后重试。'
  } finally {
    portraitLoading.value = false
  }
}

onMounted(async () => {
  if (!authStore.user) {
    await authStore.fetchUserInfo()
  }
  await loadStudentDetail()
})
</script>
