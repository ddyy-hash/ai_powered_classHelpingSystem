<template>
  <div class="panoramic-view">
    <!-- 顶部：综合评分 + 学习统计 -->
    <div class="row row-top">
      <OverallScoreCard
        :score="data.overall?.score ?? null"
        :weekly-improvement="data.overall?.weekly_improvement ?? null"
        :rank-in-class="data.overall?.rank_in_class ?? null"
        :total-in-class="data.overall?.total_in_class ?? null"
        :loading="loading"
      />
      <LearningStatsGrid
        :study-days="data.learning_stats?.study_days ?? null"
        :avg-accuracy="data.learning_stats?.avg_accuracy ?? null"
        :total-exercises="data.learning_stats?.total_exercises ?? null"
        :mastered-points="data.learning_stats?.mastered_points ?? null"
        :weekly-goal="data.weekly_goal ?? {}"
        :loading="loading"
        @update-goal="onUpdateGoal"
      />
    </div>

    <!-- 中部：能力进度条 + 雷达图 -->
    <div class="row row-middle">
      <AbilityDimensionCard
        :dimensions="data.ability_dimensions ?? []"
        :loading="loading"
        @select-dim="onSelectDim"
      />
      <AbilityRadarChart
        :indicators="radarIndicators"
        :current="radarCurrent"
        :compare="radarCompare"
        :loading="loading"
        @compare-change="onCompareChange"
      />
    </div>

    <!-- 全宽：知识点掌握度 -->
    <KnowledgeMasteryList
      :items="data.knowledge_mastery ?? []"
      :loading="loading"
    />

    <!-- 底部：薄弱知识点 + AI建议 -->
    <div class="row row-bottom">
      <WeakPointsCard
        :items="data.weak_points ?? []"
        :loading="loading"
        @generate-exercise="onGenerateExercise"
        @go-chat="onGoChat"
      />
      <AiSuggestionsList
        :suggestions="data.ai_suggestions ?? []"
        :loading="loading"
      />
    </div>

    <!-- 选中维度详情面板 -->
    <transition name="slide-up">
      <div v-if="selectedDim" class="dim-detail-panel">
        <div class="dim-detail-header">
          <span class="dim-detail-title">{{ selectedDim.name }}</span>
          <span class="dim-detail-score">{{ selectedDim.score }}%</span>
          <button class="dim-close-btn" @click="selectedDim = null">✕</button>
        </div>
        <div class="dim-detail-body">
          <div class="dim-detail-row">
            <span>目标分数</span>
            <strong>{{ selectedDim.target }}%</strong>
          </div>
          <div class="dim-detail-row">
            <span>趋势</span>
            <strong :class="selectedDim.trend === 'up' ? 'trend-up' : selectedDim.trend === 'down' ? 'trend-down' : ''">
              {{ selectedDim.trend === 'up' ? '↗ 上升' : selectedDim.trend === 'down' ? '↘ 下降' : '→ 稳定' }}
            </strong>
          </div>
          <div class="dim-detail-row">
            <span>与目标差距</span>
            <strong :class="selectedDim.score >= selectedDim.target ? 'trend-up' : 'trend-down'">
              {{ selectedDim.score >= selectedDim.target ? '+' : '' }}{{ selectedDim.score - selectedDim.target }}%
            </strong>
          </div>
          <div class="dim-progress-wrap">
            <div class="dim-progress-bar">
              <div class="dim-progress-fill" :style="{ width: selectedDim.score + '%' }" />
              <div class="dim-target-line" :style="{ left: Math.min(selectedDim.target, 100) + '%' }" />
            </div>
            <div class="dim-progress-labels">
              <span>0</span><span>目标 {{ selectedDim.target }}%</span><span>100</span>
            </div>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import OverallScoreCard from './OverallScoreCard.vue'
import LearningStatsGrid from './LearningStatsGrid.vue'
import AbilityDimensionCard from './AbilityDimensionCard.vue'
import AbilityRadarChart from './AbilityRadarChart.vue'
import KnowledgeMasteryList from './KnowledgeMasteryList.vue'
import WeakPointsCard from './WeakPointsCard.vue'
import AiSuggestionsList from './AiSuggestionsList.vue'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({})
  },
  radarData: {
    type: Object,
    default: () => null
  },
  loading: { type: Boolean, default: false }
})

const emit = defineEmits(['compare-change', 'update-goal', 'generate-exercise', 'go-chat'])

const router = useRouter()

// 选中维度弹出详情
const selectedDim = ref(null)

function onSelectDim(dim) {
  selectedDim.value = selectedDim.value?.key === dim.key ? null : dim
}

// 雷达图指标：优先使用 radarData，回退到 ability_dimensions
const radarIndicators = computed(() => {
  if (props.radarData?.indicators?.length) return props.radarData.indicators
  return (props.data.ability_dimensions ?? []).map(d => ({ name: d.name, max: 100 }))
})

const radarCurrent = computed(() => {
  if (props.radarData?.current) return props.radarData.current
  return {
    label: '本期得分',
    values: (props.data.ability_dimensions ?? []).map(d => d.score ?? 0)
  }
})

const radarCompare = computed(() => {
  if (props.radarData?.compare) return props.radarData.compare
  return {
    label: '目标水平',
    values: (props.data.ability_dimensions ?? []).map(d => d.target ?? 90)
  }
})

function onCompareChange(mode) {
  emit('compare-change', mode)
}

// 周目标更新
function onUpdateGoal(newTotal) {
  emit('update-goal', newTotal)
}

// 薄弱点操作
function onGenerateExercise(item) {
  emit('generate-exercise', item)
  ElMessage.success(`已为「${item.knowledge_point || item.name}」生成专项练习`)
  router.push({ path: '/exercise', query: { topic: item.knowledge_point || item.name } })
}

function onGoChat(item) {
  emit('go-chat', item)
  router.push({ path: '/chat', query: { topic: item.knowledge_point || item.name } })
}
</script>

<style scoped>
.panoramic-view {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 20px;
  overflow-y: auto;
}

.row {
  display: grid;
  gap: 20px;
}

.row-top {
  grid-template-columns: 280px 1fr;
}

.row-middle {
  grid-template-columns: 1fr 1fr;
}

.row-bottom {
  grid-template-columns: 1fr 1.4fr;
}

/* 维度详情面板 */
.dim-detail-panel {
  background: var(--glass-bg-strong);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  padding: 20px 24px;
  box-shadow: var(--shadow-float);
}

.dim-detail-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}

.dim-detail-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  flex: 1;
}

.dim-detail-score {
  font-size: 20px;
  font-weight: 700;
  color: #6366f1;
  font-variant-numeric: tabular-nums;
}

.dim-close-btn {
  width: 24px; height: 24px;
  border: none; background: none;
  color: var(--text-tertiary);
  cursor: pointer; font-size: 14px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%;
  transition: background 0.15s;
}
.dim-close-btn:hover { background: var(--glass-bg); color: var(--text-primary); }

.dim-detail-body { display: flex; flex-direction: column; gap: 10px; }

.dim-detail-row {
  display: flex; justify-content: space-between;
  font-size: 13px; color: var(--text-secondary);
}
.dim-detail-row strong { font-variant-numeric: tabular-nums; }

.trend-up   { color: #16a34a; }
.trend-down { color: #dc2626; }

.dim-progress-wrap { margin-top: 4px; }
.dim-progress-bar {
  width: 100%; height: 10px;
  background: var(--portrait-bar-track, rgba(0,0,0,0.06));
  border-radius: var(--r-full);
  overflow: visible;
  position: relative;
  margin-bottom: 6px;
}
.dim-progress-fill {
  height: 100%; border-radius: var(--r-full);
  background: linear-gradient(90deg, #6366f1, #818cf8);
  transition: width 0.8s ease;
}
.dim-target-line {
  position: absolute; top: -3px; bottom: -3px;
  width: 2px; background: rgba(100,116,139,0.5);
  border-radius: 1px; transform: translateX(-50%);
}
.dim-progress-labels {
  display: flex; justify-content: space-between;
  font-size: 10px; color: var(--text-tertiary);
}

/* 动画 */
.slide-up-enter-active, .slide-up-leave-active { transition: all 0.25s ease; }
.slide-up-enter-from { opacity: 0; transform: translateY(12px); }
.slide-up-leave-to   { opacity: 0; transform: translateY(12px); }

/* 响应式 */
@media (max-width: 1024px) {
  .row-top,
  .row-middle,
  .row-bottom {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .panoramic-view {
    padding: 14px;
    gap: 14px;
  }
}
</style>
