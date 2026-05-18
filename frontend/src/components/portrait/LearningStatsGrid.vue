<template>
  <div class="learning-stats-card portrait-card">
    <div class="card-header">
      <span class="card-title">学习数据统计</span>
    </div>

    <div class="stats-grid">
      <div
        v-for="stat in statsItems"
        :key="stat.key"
        class="stat-item"
        :class="`stat-${stat.color}`"
      >
        <div class="stat-value" :class="`text-${stat.color}`">
          {{ loading ? '--' : stat.value }}
        </div>
        <div class="stat-label">{{ stat.label }}</div>
      </div>
    </div>

    <div class="weekly-goal">
      <div class="goal-title-row">
        <span class="goal-title">本周学习目标</span>
        <button v-if="!editingGoal" class="goal-edit-btn" @click="startEditGoal" title="修改目标">
          <svg viewBox="0 0 20 20" fill="currentColor">
            <path d="M13.586 3.586a2 2 0 112.828 2.828l-.793.793-2.828-2.828.793-.793zM11.379 5.793L3 14.172V17h2.828l8.38-8.379-2.83-2.828z"/>
          </svg>
        </button>
        <div v-else class="goal-edit-controls">
          <input
            v-model.number="editGoalValue"
            type="number"
            min="1"
            max="200"
            class="goal-input"
            @keyup.enter="confirmEditGoal"
            @keyup.escape="cancelEditGoal"
          />
          <button class="goal-confirm-btn" @click="confirmEditGoal">✓</button>
          <button class="goal-cancel-btn" @click="cancelEditGoal">✕</button>
        </div>
      </div>

      <div class="goal-progress">
        <div class="goal-info">
          <span class="goal-text">完成练习题</span>
          <span class="goal-numbers">
            {{ loading ? '--' : weeklyGoal.completed }}/{{ loading ? '--' : weeklyGoal.total }}
          </span>
        </div>
        <div class="goal-bar">
          <div
            class="goal-fill"
            :style="{ width: loading ? '0%' : goalPercent + '%' }"
          />
        </div>
        <div class="goal-percent-row">
          <span class="goal-percent-text">{{ loading ? '--' : goalPercent }}% 完成</span>
          <span v-if="goalPercent >= 100" class="goal-badge">🎉 达成</span>
          <span v-else-if="goalPercent >= 60" class="goal-badge goal-badge-ok">加油！</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  studyDays: { type: Number, default: null },
  avgAccuracy: { type: Number, default: null },
  totalExercises: { type: Number, default: null },
  masteredPoints: { type: Number, default: null },
  weeklyGoal: {
    type: Object,
    default: () => ({ completed: 0, total: 20, percentage: 0 })
  },
  loading: { type: Boolean, default: false }
})

const emit = defineEmits(['update-goal'])

const editingGoal = ref(false)
const editGoalValue = ref(20)

function startEditGoal() {
  editGoalValue.value = props.weeklyGoal?.total ?? 20
  editingGoal.value = true
}

function confirmEditGoal() {
  const val = Math.max(1, Math.min(200, Number(editGoalValue.value) || 20))
  emit('update-goal', val)
  editingGoal.value = false
}

function cancelEditGoal() {
  editingGoal.value = false
}

const statsItems = computed(() => [
  {
    key: 'days',
    value: props.studyDays ?? '--',
    label: '累计学习天数',
    color: 'blue'
  },
  {
    key: 'accuracy',
    value: props.avgAccuracy !== null ? props.avgAccuracy.toFixed(1) + '%' : '--',
    label: '平均正确率',
    color: 'green'
  },
  {
    key: 'exercises',
    value: props.totalExercises !== null ? props.totalExercises.toLocaleString() : '--',
    label: '解题数量',
    color: 'purple'
  },
  {
    key: 'mastered',
    value: props.masteredPoints ?? '--',
    label: '知识点掌握',
    color: 'yellow'
  }
])

const goalPercent = computed(() => {
  if (!props.weeklyGoal?.total) return 0
  return Math.min(100, Math.round((props.weeklyGoal.completed / props.weeklyGoal.total) * 100))
})
</script>

<style scoped>
.learning-stats-card {
  padding: 24px;
  background: var(--glass-bg-strong);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
}

.learning-stats-card:hover {
  transform: var(--portrait-hover-lift);
  box-shadow: var(--shadow-float);
}

.card-header {
  margin-bottom: 18px;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  font-family: var(--font-ui);
}

.stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 20px;
}

.stat-item {
  text-align: center;
  padding: 16px 12px;
  border-radius: var(--r-md);
}

.stat-blue   { background: var(--portrait-stat-blue-bg); }
.stat-green  { background: var(--portrait-stat-green-bg); }
.stat-purple { background: var(--portrait-stat-purple-bg); }
.stat-yellow { background: var(--portrait-stat-yellow-bg); }

.stat-value {
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 6px;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-display);
}

.text-blue   { color: var(--portrait-stat-blue-text); }
.text-green  { color: var(--portrait-stat-green-text); }
.text-purple { color: var(--portrait-stat-purple-text); }
.text-yellow { color: var(--portrait-stat-yellow-text); }

.stat-label {
  font-size: 12px;
  color: var(--text-secondary);
}

/* 周目标 */
.weekly-goal {
  background: var(--glass-bg);
  padding: 16px;
  border-radius: var(--r-md);
  border: 1px solid var(--glass-border);
}

.goal-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.goal-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  flex: 1;
}

.goal-edit-btn {
  width: 24px; height: 24px; padding: 4px;
  border: 1px solid var(--glass-border);
  border-radius: var(--r-sm);
  background: var(--glass-bg);
  color: var(--text-tertiary);
  cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  transition: background 0.15s, color 0.15s;
}
.goal-edit-btn:hover {
  background: rgba(99,102,241,0.1);
  color: #6366f1;
  border-color: rgba(99,102,241,0.3);
}
.goal-edit-btn svg { width: 12px; height: 12px; }

.goal-edit-controls {
  display: flex; align-items: center; gap: 4px;
}

.goal-input {
  width: 56px; height: 26px;
  border: 1px solid rgba(99,102,241,0.4);
  border-radius: var(--r-sm);
  background: var(--glass-bg-strong);
  color: var(--text-primary);
  font-size: 13px; font-weight: 600;
  text-align: center;
  outline: none;
  padding: 0 4px;
}
.goal-input:focus { border-color: #6366f1; }

.goal-confirm-btn, .goal-cancel-btn {
  width: 22px; height: 22px;
  border-radius: var(--r-sm);
  border: none;
  font-size: 12px; font-weight: 700;
  cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  transition: background 0.15s;
}
.goal-confirm-btn {
  background: rgba(22,163,74,0.15); color: #16a34a;
}
.goal-confirm-btn:hover { background: rgba(22,163,74,0.28); }
.goal-cancel-btn {
  background: rgba(220,38,38,0.1); color: #dc2626;
}
.goal-cancel-btn:hover { background: rgba(220,38,38,0.2); }

.goal-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.goal-text {
  font-size: 13px;
  color: var(--text-secondary);
}

.goal-numbers {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}

.goal-bar {
  width: 100%;
  height: 6px;
  background: var(--portrait-bar-track);
  border-radius: var(--r-full);
  overflow: hidden;
  margin-bottom: 6px;
}

.goal-fill {
  height: 100%;
  background: var(--portrait-progress-gradient);
  border-radius: var(--r-full);
  transition: width 0.8s var(--ease-out);
}

.goal-percent-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.goal-percent-text {
  font-size: 11px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
}

.goal-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  background: rgba(22,163,74,0.12);
  color: #16a34a;
  border-radius: var(--r-full);
}
.goal-badge-ok {
  background: rgba(245,158,11,0.12);
  color: #d97706;
}
</style>
