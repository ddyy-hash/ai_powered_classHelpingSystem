<template>
  <div class="overall-score-card portrait-card">
    <div class="score-main">
      <div class="score-number">{{ displayScore }}</div>
      <div class="score-label">综合认知水平</div>
      <div
        v-if="weeklyImprovement !== null"
        class="score-improvement"
        :class="weeklyImprovement >= 0 ? 'positive' : 'negative'"
      >
        {{ weeklyImprovement >= 0 ? '↗' : '↘' }}
        较上周{{ weeklyImprovement >= 0 ? '提升' : '下降' }}
        {{ Math.abs(weeklyImprovement) }}%
      </div>
    </div>

    <div v-if="rankInClass" class="rank-badge">
      <span class="rank-num">{{ rankInClass }}</span>
      <span class="rank-label">/ {{ totalInClass }} 班级排名</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  score: { type: Number, default: null },
  weeklyImprovement: { type: Number, default: null },
  rankInClass: { type: Number, default: null },
  totalInClass: { type: Number, default: null },
  loading: { type: Boolean, default: false }
})

const displayScore = computed(() => {
  if (props.loading || props.score === null) return '--'
  return props.score.toFixed(1)
})
</script>

<style scoped>
.overall-score-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 28px 24px;
  background: var(--portrait-score-bg);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
}

.overall-score-card:hover {
  transform: var(--portrait-hover-lift);
  box-shadow: var(--shadow-float);
}

.score-main {
  text-align: center;
}

.score-number {
  font-size: 52px;
  font-weight: 700;
  line-height: 1;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  font-family: var(--font-display);
  background: var(--portrait-gradient);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.score-label {
  font-size: 14px;
  color: var(--text-secondary);
  margin-top: 8px;
  font-family: var(--font-ui);
}

.score-improvement {
  font-size: 13px;
  font-weight: 600;
  margin-top: 6px;
}

.score-improvement.positive {
  color: var(--portrait-positive);
}

.score-improvement.negative {
  color: var(--danger);
}

.rank-badge {
  display: flex;
  align-items: baseline;
  gap: 4px;
  padding: 6px 14px;
  background: var(--glass-bg);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-full);
  margin-top: 4px;
}

.rank-num {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.rank-label {
  font-size: 12px;
  color: var(--text-tertiary);
}
</style>
