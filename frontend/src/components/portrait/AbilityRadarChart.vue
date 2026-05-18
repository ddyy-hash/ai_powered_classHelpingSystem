<template>
  <div class="radar-chart-card portrait-card">
    <div class="card-header">
      <span class="card-title">能力雷达图</span>
      <div class="compare-tabs">
        <button
          v-for="opt in compareOptions"
          :key="opt.value"
          class="compare-tab"
          :class="{ active: compareMode === opt.value }"
          @click="compareMode = opt.value; $emit('compare-change', opt.value)"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <div class="chart-wrap">
      <svg :viewBox="`0 0 ${SIZE} ${SIZE}`" class="radar-svg" aria-hidden="true">
        <!-- 网格层 -->
        <g class="grid-layer">
          <polygon
            v-for="level in LEVELS"
            :key="level"
            :points="gridPoints(level)"
            class="grid-polygon"
          />
          <line
            v-for="(axis, i) in axes"
            :key="'axis-' + i"
            :x1="CENTER"
            :y1="CENTER"
            :x2="axis.x"
            :y2="axis.y"
            class="grid-line"
          />
        </g>

        <!-- 对比系列（半透明） -->
        <polygon
          v-if="compareValues.length"
          :points="seriesPoints(compareValues)"
          class="series-compare"
        />

        <!-- 当前系列 -->
        <polygon
          v-if="currentValues.length"
          :points="seriesPoints(currentValues)"
          class="series-current"
        />

        <!-- 当前系列数据点 -->
        <circle
          v-for="(pt, i) in seriesCoords(currentValues)"
          :key="'pt-' + i"
          :cx="pt.x"
          :cy="pt.y"
          r="4"
          class="data-point"
        />

        <!-- 轴标签 -->
        <text
          v-for="(axis, i) in axes"
          :key="'label-' + i"
          :x="axis.labelX"
          :y="axis.labelY"
          text-anchor="middle"
          dominant-baseline="middle"
          class="axis-label"
        >
          {{ indicators[i]?.name }}
        </text>
      </svg>

      <!-- 图例 -->
      <div class="legend">
        <div class="legend-item">
          <span class="legend-dot current" />
          <span>{{ currentLabel }}</span>
        </div>
        <div v-if="compareValues.length" class="legend-item">
          <span class="legend-dot compare" />
          <span>{{ compareLabel }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  indicators: {
    type: Array,
    default: () => [
      { name: '概念理解', max: 100 },
      { name: '应用分析', max: 100 },
      { name: '综合评价', max: 100 },
      { name: '记忆回顾', max: 100 },
      { name: '逻辑推理', max: 100 },
      { name: '实践创新', max: 100 },
    ]
  },
  current: {
    type: Object,
    default: () => ({ label: '本期得分', values: [] })
  },
  compare: {
    type: Object,
    default: () => ({ label: '目标水平', values: [] })
  },
  loading: { type: Boolean, default: false }
})

const emit = defineEmits(['compare-change'])

const compareMode = ref('target')
const compareOptions = [
  { label: '目标', value: 'target' },
  { label: '均值', value: 'class_avg' },
  { label: '历史', value: 'history' }
]

const SIZE = 280
const CENTER = SIZE / 2
const RADIUS = 100
const LEVELS = [20, 40, 60, 80, 100]

const n = computed(() => props.indicators.length || 6)

function angleOf(i) {
  return (Math.PI * 2 * i) / n.value - Math.PI / 2
}

const axes = computed(() =>
  props.indicators.map((ind, i) => {
    const angle = angleOf(i)
    const cos = Math.cos(angle)
    const sin = Math.sin(angle)
    return {
      x: CENTER + RADIUS * cos,
      y: CENTER + RADIUS * sin,
      labelX: CENTER + (RADIUS + 20) * cos,
      labelY: CENTER + (RADIUS + 20) * sin
    }
  })
)

function gridPoints(level) {
  const r = (RADIUS * level) / 100
  return props.indicators.map((_, i) => {
    const angle = angleOf(i)
    return `${CENTER + r * Math.cos(angle)},${CENTER + r * Math.sin(angle)}`
  }).join(' ')
}

const currentValues = computed(() => {
  if (props.loading) return []
  return props.current?.values || []
})

const compareValues = computed(() => {
  if (props.loading) return []
  return props.compare?.values || []
})

const currentLabel = computed(() => props.current?.label || '本期得分')
const compareLabel = computed(() => props.compare?.label || '目标水平')

function seriesCoords(values) {
  return values.map((val, i) => {
    const angle = angleOf(i)
    const r = (RADIUS * Math.min(100, val)) / 100
    return {
      x: CENTER + r * Math.cos(angle),
      y: CENTER + r * Math.sin(angle)
    }
  })
}

function seriesPoints(values) {
  return seriesCoords(values).map(p => `${p.x},${p.y}`).join(' ')
}
</script>

<style scoped>
.radar-chart-card {
  padding: 24px;
  background: var(--glass-bg-strong);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
}

.radar-chart-card:hover {
  transform: var(--portrait-hover-lift);
  box-shadow: var(--shadow-float);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  font-family: var(--font-ui);
}

.compare-tabs {
  display: flex;
  gap: 4px;
  background: var(--glass-bg);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-md);
  padding: 3px;
}

.compare-tab {
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  background: transparent;
  border: none;
  border-radius: var(--r-sm);
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast);
  font-family: var(--font-ui);
}

.compare-tab.active {
  background: var(--portrait-gradient);
  color: #fff;
}

.chart-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
}

.radar-svg {
  width: 100%;
  max-width: 280px;
  height: auto;
  overflow: visible;
}

/* 网格 */
.grid-polygon {
  fill: none;
  stroke: var(--glass-border-hi);
  stroke-width: 1;
}

.grid-line {
  stroke: var(--glass-border-hi);
  stroke-width: 1;
}

/* 对比系列 */
.series-compare {
  fill: rgba(107, 79, 168, 0.12);
  stroke: var(--portrait-dim-5);
  stroke-width: 1.5;
  stroke-dasharray: 4 2;
}

/* 当前系列 */
.series-current {
  fill: rgba(90, 127, 212, 0.18);
  stroke: var(--portrait-accent-border);
  stroke-width: 2;
}

.data-point {
  fill: var(--portrait-accent-border);
  stroke: #fff;
  stroke-width: 2;
}

/* 轴标签 */
.axis-label {
  font-size: 11px;
  fill: var(--text-secondary);
  font-family: var(--font-ui);
}

/* 图例 */
.legend {
  display: flex;
  gap: 16px;
  justify-content: center;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-secondary);
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.legend-dot.current {
  background: var(--portrait-accent-border);
}

.legend-dot.compare {
  background: var(--portrait-dim-5);
  opacity: 0.6;
}
</style>
