<template>
  <div class="mastery-card portrait-card">
    <div class="section-header">
      <span class="section-title">知识点掌握程度评估</span>
      <span class="section-count" v-if="items.length">{{ items.length }} 个知识点</span>
    </div>

    <div class="mastery-intro">
      <div class="mastery-description">
        <strong>关于掌握度：</strong>每一个知识点都是通往更高阶能力的基石，
        分数较低的知识点正是你接下来最明确的提分机会。
        <span class="highlight">夯实这里，进步最快！</span>
      </div>
    </div>

    <div v-if="loading" class="skeleton-list">
      <div v-for="i in 5" :key="i" class="skeleton-item" />
    </div>

    <div v-else-if="items.length" class="mastery-list">
      <div
        v-for="(item, index) in visibleItems"
        :key="item.knowledge_point_id || index"
        class="mastery-item"
        :class="levelClass(item)"
      >
        <!-- 左侧：排名 + 名称 -->
        <div class="mastery-left">
          <span class="mastery-rank" :class="rankClass(index)">{{ index + 1 }}</span>
          <div class="mastery-name-wrap">
            <div class="mastery-name">{{ item.name }}</div>
            <div class="mastery-sub" v-if="item.latest_source">{{ item.latest_source }}</div>
          </div>
        </div>

        <!-- 中间：进度条 -->
        <div class="mastery-progress">
          <div class="progress-bar">
            <div
              class="progress-fill"
              :class="fillClass(item)"
              :style="{ width: scorePercent(item) + '%' }"
            />
          </div>
        </div>

        <!-- 右侧：分数 + 趋势 + 7天预测 -->
        <div class="mastery-right">
          <span class="mastery-score" :class="scoreColorClass(item)">
            {{ scorePercent(item).toFixed(1) }}%
          </span>
          <span v-if="trendIcon(item)" class="trend-icon" :class="trendClass(item)">
            {{ trendIcon(item) }}
          </span>
          <span v-if="item.predicted_mastery_7d != null" class="predicted-badge">
            7d {{ item.predicted_mastery_7d.toFixed(1) }}%
          </span>
        </div>
      </div>
    </div>

    <div v-else class="empty-state">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2"/>
        <rect x="9" y="3" width="6" height="4" rx="1"/>
        <path d="M9 12h6M9 16h4"/>
      </svg>
      <span>完成更多练习与作业后，知识点掌握数据将在此展示。</span>
    </div>

    <button
      v-if="!loading && items.length > INITIAL_LIMIT"
      class="expand-btn"
      @click="expanded = !expanded"
    >
      {{ expanded ? '收起' : `展开全部 ${items.length} 个知识点` }}
    </button>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

const INITIAL_LIMIT = 8

const props = defineProps({
  items: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})

const expanded = ref(false)

const visibleItems = computed(() =>
  expanded.value ? props.items : props.items.slice(0, INITIAL_LIMIT)
)

/** score 字段可能是 0–1 浮点或 0–100 百分比 */
function scorePercent(item) {
  const raw =
    item.current_mastery_percent ??
    item.mastery_percent ??
    (item.score != null ? (item.score <= 1.0 ? item.score * 100 : item.score) : null) ??
    (item.mastery_level != null ? item.mastery_level * 100 : null) ??
    0
  return Math.max(0, Math.min(100, Number(raw)))
}

function levelClass(item) {
  const pct = scorePercent(item)
  if (pct >= 80) return 'level-good'
  if (pct >= 60) return 'level-ok'
  if (pct >= 40) return 'level-warn'
  return 'level-danger'
}

function fillClass(item) {
  const pct = scorePercent(item)
  if (pct >= 80) return 'fill-good'
  if (pct >= 60) return 'fill-ok'
  if (pct >= 40) return 'fill-warn'
  return 'fill-danger'
}

function scoreColorClass(item) {
  const pct = scorePercent(item)
  if (pct >= 80) return 'color-good'
  if (pct >= 60) return 'color-ok'
  if (pct >= 40) return 'color-warn'
  return 'color-danger'
}

function rankClass(index) {
  if (index === 0) return 'rank-1'
  if (index === 1) return 'rank-2'
  if (index === 2) return 'rank-3'
  return 'rank-default'
}

function trendIcon(item) {
  const t = item.mastery_trend
  if (t === 'up') return '↗'
  if (t === 'down') return '↘'
  return ''
}

function trendClass(item) {
  const t = item.mastery_trend
  if (t === 'up') return 'trend-up'
  if (t === 'down') return 'trend-down'
  return ''
}
</script>

<style scoped>
.mastery-card {
  padding: 28px;
  background: var(--glass-bg-strong);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
}
.mastery-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-float);
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 14px;
  margin-bottom: 18px;
  border-bottom: 2px solid rgba(90, 127, 212, 0.1);
}
.section-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
  font-family: var(--font-ui);
}
.section-count {
  font-size: 12px;
  color: var(--text-tertiary);
  background: var(--glass-bg);
  padding: 3px 10px;
  border-radius: var(--r-full);
  border: 1px solid var(--glass-border);
}

.mastery-intro { margin-bottom: 20px; }
.mastery-description {
  background: linear-gradient(135deg, rgba(255, 243, 205, 0.85) 0%, rgba(255, 250, 230, 0.85) 100%);
  padding: 14px 18px;
  border-radius: var(--r-md);
  border-left: 4px solid var(--amber-500, #f59e0b);
  line-height: 1.7;
  font-size: 13px;
  color: var(--text-primary);
}
.highlight { color: var(--amber-400, #fbbf24); font-weight: 600; }

/* 列表 */
.mastery-list { display: flex; flex-direction: column; gap: 6px; }

.mastery-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--r-md);
  border: 1px solid transparent;
  transition: background 0.15s, border-color 0.15s;
}
.mastery-item:hover {
  background: rgba(90, 127, 212, 0.04);
  border-color: var(--glass-border);
}

/* 左侧 */
.mastery-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 0 0 180px;
  min-width: 0;
}
.mastery-rank {
  width: 22px; height: 22px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%;
  font-size: 11px; font-weight: 700; flex-shrink: 0;
}
.rank-1       { background: rgba(245,158,11,0.18); color: #d97706; }
.rank-2       { background: rgba(107,114,128,0.15); color: #6b7280; }
.rank-3       { background: rgba(180,83,9,0.12); color: #b45309; }
.rank-default { background: var(--glass-bg); color: var(--text-tertiary); }

.mastery-name-wrap { min-width: 0; }
.mastery-name {
  font-size: 13px; font-weight: 500;
  color: var(--text-primary);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.mastery-sub {
  font-size: 11px; color: var(--text-tertiary);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  margin-top: 1px;
}

/* 进度条 */
.mastery-progress { flex: 1; }
.progress-bar {
  width: 100%;
  height: 8px;
  background: var(--portrait-bar-track, rgba(0,0,0,0.06));
  border-radius: var(--r-full);
  overflow: hidden;
}
.progress-fill {
  height: 100%; border-radius: var(--r-full);
  transition: width 0.8s var(--ease-out, ease);
}
.fill-good    { background: #22c55e; }
.fill-ok      { background: #3b82f6; }
.fill-warn    { background: #f59e0b; }
.fill-danger  { background: #ef4444; }

/* 右侧 */
.mastery-right {
  display: flex;
  align-items: center;
  gap: 5px;
  flex: 0 0 auto;
  min-width: 90px;
  justify-content: flex-end;
}
.mastery-score {
  font-size: 13px; font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.color-good    { color: #16a34a; }
.color-ok      { color: #2563eb; }
.color-warn    { color: #d97706; }
.color-danger  { color: #dc2626; }

.trend-icon {
  font-size: 12px; font-weight: 700;
}
.trend-up   { color: #16a34a; }
.trend-down { color: #dc2626; }

.predicted-badge {
  font-size: 10px;
  padding: 1px 6px;
  background: rgba(99,102,241,0.1);
  color: #6366f1;
  border-radius: var(--r-full);
  white-space: nowrap;
}

/* 骨架屏 */
.skeleton-list { display: flex; flex-direction: column; gap: 10px; }
.skeleton-item {
  height: 44px;
  background: var(--glass-bg);
  border-radius: var(--r-md);
  animation: skeleton-pulse 1.4s ease-in-out infinite;
}
@keyframes skeleton-pulse {
  0%, 100% { opacity: 0.5; }
  50% { opacity: 1; }
}

/* 空状态 */
.empty-state {
  display: flex; flex-direction: column; align-items: center;
  gap: 10px; padding: 32px;
  color: var(--text-tertiary); font-size: 13px; text-align: center;
}
.empty-state svg { width: 32px; height: 32px; opacity: 0.4; }

/* 展开按钮 */
.expand-btn {
  display: block; width: 100%;
  margin-top: 14px; padding: 9px;
  font-size: 13px; font-weight: 500;
  color: var(--portrait-accent-border, #6366f1);
  background: var(--portrait-gradient-soft, rgba(99,102,241,0.06));
  border: 1px solid rgba(99, 102, 241, 0.2);
  border-radius: var(--r-md);
  cursor: pointer;
  transition: background 0.15s;
  font-family: var(--font-ui);
}
.expand-btn:hover { background: rgba(99, 102, 241, 0.12); }
</style>
