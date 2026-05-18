<template>
  <div class="ability-dimension-card portrait-card">
    <div class="card-header">
      <span class="card-title">认知能力分析</span>
      <span class="overall-badge" v-if="!loading && overallScore > 0">
        综合 {{ overallScore }}%
      </span>
    </div>

    <div v-if="loading" class="skeleton-list">
      <div v-for="i in 6" :key="i" class="skeleton-dim" />
    </div>

    <div v-else class="ability-list">
      <div
        v-for="(dim, index) in dimensions"
        :key="dim.key || index"
        class="ability-item"
        @click="$emit('select-dim', dim)"
      >
        <div class="ability-info">
          <span class="ability-name">{{ dim.name }}</span>
          <div class="ability-right">
            <span class="trend-arrow" v-if="dim.trend === 'up'" title="提升中">↗</span>
            <span class="trend-arrow trend-down" v-else-if="dim.trend === 'down'" title="下降中">↘</span>
            <span class="ability-score" :style="{ color: dimColor(index) }">
              {{ dim.score }}%
            </span>
          </div>
        </div>

        <!-- 进度条 + 目标线 -->
        <div class="ability-bar-wrap">
          <div class="ability-bar">
            <div
              class="ability-fill"
              :style="{ width: dim.score + '%', backgroundColor: dimColor(index) }"
            />
            <!-- 目标线 -->
            <div
              v-if="dim.target"
              class="target-line"
              :style="{ left: Math.min(dim.target, 100) + '%' }"
              :title="`目标 ${dim.target}%`"
            />
          </div>
          <div class="bar-labels">
            <span class="bar-label-score" :style="{ color: dimColor(index) }">{{ dim.score }}%</span>
            <span class="bar-label-target" v-if="dim.target">目标 {{ dim.target }}%</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="!loading && dimensions.length === 0" class="empty-state">
      <span>能力数据生成中，完成更多练习后可见</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

defineEmits(['select-dim'])

const props = defineProps({
  dimensions: {
    type: Array,
    default: () => [
      { name: '概念理解', score: 0, key: 'concept',     target: 90 },
      { name: '应用分析', score: 0, key: 'application', target: 90 },
      { name: '综合评价', score: 0, key: 'analysis',    target: 90 },
      { name: '记忆回顾', score: 0, key: 'memory',      target: 90 },
      { name: '逻辑推理', score: 0, key: 'logic',       target: 90 },
      { name: '实践创新', score: 0, key: 'innovation',  target: 90 },
    ]
  },
  loading: { type: Boolean, default: false },
})

const DIM_COLORS = [
  '#6366f1', // indigo   — 概念理解
  '#22c55e', // green    — 应用分析
  '#f59e0b', // amber    — 综合评价
  '#3b82f6', // blue     — 记忆回顾
  '#ec4899', // pink     — 逻辑推理
  '#14b8a6', // teal     — 实践创新
]

function dimColor(index) {
  return DIM_COLORS[index % DIM_COLORS.length]
}

const overallScore = computed(() => {
  if (!props.dimensions.length) return 0
  const sum = props.dimensions.reduce((acc, d) => acc + (Number(d.score) || 0), 0)
  return Math.round(sum / props.dimensions.length)
})
</script>

<style scoped>
.ability-dimension-card {
  padding: 24px;
  background: var(--glass-bg-strong);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
  cursor: default;
}
.ability-dimension-card:hover {
  transform: var(--portrait-hover-lift, translateY(-2px));
  box-shadow: var(--shadow-float);
}

.card-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 20px;
}
.card-title {
  font-size: 15px; font-weight: 600;
  color: var(--text-primary); font-family: var(--font-ui);
}
.overall-badge {
  font-size: 11px; font-weight: 700;
  padding: 2px 9px;
  background: rgba(99,102,241,0.1);
  color: #6366f1;
  border-radius: var(--r-full);
  border: 1px solid rgba(99,102,241,0.2);
}

/* 列表 */
.ability-list { display: flex; flex-direction: column; gap: 14px; }

.ability-item {
  display: flex; flex-direction: column; gap: 6px;
  padding: 8px 10px;
  border-radius: var(--r-md);
  cursor: pointer;
  transition: background 0.15s;
}
.ability-item:hover { background: rgba(99,102,241,0.04); }

.ability-info {
  display: flex; justify-content: space-between; align-items: center;
}
.ability-name {
  font-size: 13px; font-weight: 500; color: var(--text-primary);
}
.ability-right { display: flex; align-items: center; gap: 5px; }

.trend-arrow {
  font-size: 12px; font-weight: 700; color: #16a34a;
}
.trend-down { color: #dc2626; }

.ability-score {
  font-size: 13px; font-weight: 700;
  font-variant-numeric: tabular-nums;
}

/* 进度条 */
.ability-bar-wrap { display: flex; flex-direction: column; gap: 3px; }

.ability-bar {
  width: 100%; height: 8px;
  background: var(--portrait-bar-track, rgba(0,0,0,0.06));
  border-radius: var(--r-full);
  overflow: visible;
  position: relative;
}
.ability-fill {
  height: 100%; border-radius: var(--r-full);
  transition: width 0.8s var(--ease-out, ease);
  position: relative;
}

/* 目标线 */
.target-line {
  position: absolute;
  top: -3px; bottom: -3px;
  width: 2px;
  background: rgba(100,116,139,0.5);
  border-radius: 1px;
  transform: translateX(-50%);
}
.target-line::after {
  content: '';
  position: absolute;
  top: -4px; left: 50%;
  transform: translateX(-50%);
  width: 0; height: 0;
  border-left: 3px solid transparent;
  border-right: 3px solid transparent;
  border-top: 4px solid rgba(100,116,139,0.6);
}

.bar-labels {
  display: flex; justify-content: space-between;
  font-size: 10px;
}
.bar-label-score { font-weight: 600; font-variant-numeric: tabular-nums; }
.bar-label-target { color: var(--text-tertiary); }

/* 骨架 */
.skeleton-list { display: flex; flex-direction: column; gap: 14px; }
.skeleton-dim {
  height: 52px; background: var(--glass-bg);
  border-radius: var(--r-md); animation: skeleton-pulse 1.4s ease-in-out infinite;
}
@keyframes skeleton-pulse { 0%, 100% { opacity: 0.5; } 50% { opacity: 1; } }

/* 空状态 */
.empty-state {
  text-align: center; padding: 24px;
  color: var(--text-tertiary); font-size: 13px;
}
</style>
