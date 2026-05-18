<template>
  <div class="weak-points-card portrait-card">
    <div class="section-header">
      <span class="section-title">薄弱知识点</span>
      <span class="section-count" v-if="items.length">Top {{ items.length }}</span>
    </div>

    <div v-if="loading" class="skeleton-list">
      <div v-for="i in 3" :key="i" class="skeleton-item" />
    </div>

    <div v-else-if="items.length" class="weak-list">
      <div
        v-for="(item, index) in items"
        :key="item.knowledge_point_id || index"
        class="weak-item"
      >
        <div class="weak-rank" :class="rankClass(index)">{{ index + 1 }}</div>

        <div class="weak-info">
          <div class="weak-name-row">
            <span class="weak-name">{{ item.knowledge_point || item.name }}</span>
            <span v-if="index === 0" class="priority-tag">🔥 重点突破</span>
            <span v-else-if="(item.issue_count || 0) > 2" class="priority-tag secondary">高频错误</span>
          </div>
          <div class="weak-meta">
            <span class="meta-item">
              掌握度
              <strong :class="masteryColorClass(masteryPct(item))">{{ masteryPct(item).toFixed(0) }}%</strong>
            </span>
            <span v-if="item.predicted_mastery_7d != null" class="meta-item predicted">
              <span class="meta-arrow" :class="trend7dClass(item)">{{ trend7dIcon(item) }}</span>
              7天后 {{ Number(item.predicted_mastery_7d).toFixed(1) }}%
            </span>
            <span v-if="item.delta_7d != null" class="meta-item" :class="item.delta_7d >= 0 ? 'trend-up' : 'trend-down'">
              Δ{{ item.delta_7d > 0 ? '+' : '' }}{{ Number(item.delta_7d).toFixed(1) }}
            </span>
            <span v-if="item.mastery_trend && item.mastery_trend !== 'stable'"
              class="meta-item" :class="'trend-' + item.mastery_trend">
              {{ trendLabel(item.mastery_trend) }}
            </span>
            <span v-if="item.issue_count > 0" class="meta-item">{{ item.issue_count }} 处错误</span>
          </div>
          <div v-if="item.latest_source" class="weak-source">{{ item.latest_source }}</div>

          <!-- DyGKT 7天掌握度预测轨迹迷你折线图 -->
          <div v-if="item.trajectory_7d?.length === 7" class="trajectory-wrap">
            <svg class="trajectory-spark" viewBox="0 0 84 24" preserveAspectRatio="none">
              <!-- 基准线 (当前掌握度) -->
              <line
                x1="0" :y1="trajectoryY(masteryPct(item))"
                x2="84" :y2="trajectoryY(masteryPct(item))"
                stroke="rgba(99,102,241,0.2)" stroke-width="1" stroke-dasharray="3,2"
              />
              <!-- 预测轨迹 -->
              <polyline
                :points="trajectoryPoints(item.trajectory_7d)"
                fill="none"
                :stroke="item.delta_7d >= 0 ? '#22c55e' : '#ef4444'"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
              <!-- 终点圆点 -->
              <circle
                v-if="item.trajectory_7d.length"
                :cx="84 - 2"
                :cy="trajectoryY(item.trajectory_7d[6])"
                r="2.5"
                :fill="item.delta_7d >= 0 ? '#22c55e' : '#ef4444'"
              />
            </svg>
            <span class="trajectory-label">7天预测轨迹</span>
          </div>
        </div>

        <div class="weak-bar-wrap">
          <div class="weak-bar">
            <div
              class="weak-bar-fill"
              :class="masteryColorClass(masteryPct(item))"
              :style="{ width: masteryPct(item) + '%' }"
            />
          </div>
        </div>

        <div class="weak-actions">
          <button class="action-btn" @click="$emit('generate-exercise', item)" title="生成练习">
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path d="M9 2a1 1 0 000 2h2a1 1 0 100-2H9z"/>
              <path fill-rule="evenodd" d="M4 5a2 2 0 012-2 3 3 0 003 3h2a3 3 0 003-3 2 2 0 012 2v11a2 2 0 01-2 2H6a2 2 0 01-2-2V5zm3 4a1 1 0 000 2h.01a1 1 0 100-2H7zm3 0a1 1 0 000 2h3a1 1 0 100-2h-3zm-3 4a1 1 0 100 2h.01a1 1 0 100-2H7zm3 0a1 1 0 100 2h3a1 1 0 100-2h-3z" clip-rule="evenodd"/>
            </svg>
          </button>
          <button class="action-btn" @click="$emit('go-chat', item)" title="追问知识点">
            <svg viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M18 10c0 3.866-3.582 7-8 7a8.841 8.841 0 01-4.083-.98L2 17l1.338-3.123C2.493 12.767 2 11.434 2 10c0-3.866 3.582-7 8-7s8 3.134 8 7zM7 9H5v2h2V9zm8 0h-2v2h2V9zM9 9h2v2H9V9z" clip-rule="evenodd"/>
            </svg>
          </button>
        </div>
      </div>
    </div>

    <div v-else class="empty-state">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
      </svg>
      <span>暂无薄弱知识点，继续保持！</span>
    </div>
  </div>
</template>

<script setup>
defineEmits(['generate-exercise', 'go-chat'])

defineProps({
  items: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})

function masteryPct(item) {
  const raw =
    item.current_mastery_percent ??
    (item.mastery_level != null ? item.mastery_level * 100 : null) ??
    0
  return Math.max(0, Math.min(100, Number(raw)))
}

function masteryColorClass(pct) {
  if (pct >= 70) return 'level-ok'
  if (pct >= 40) return 'level-warn'
  return 'level-danger'
}

function rankClass(index) {
  if (index === 0) return 'rank-1'
  if (index === 1) return 'rank-2'
  if (index === 2) return 'rank-3'
  return 'rank-default'
}

function trendLabel(trend) {
  if (trend === 'up') return '↗ 回升'
  if (trend === 'down') return '↘ 下降'
  return '→ 稳定'
}

function trend7dIcon(item) {
  if (item.predicted_mastery_7d == null) return ''
  const diff = item.predicted_mastery_7d - masteryPct(item)
  return diff > 0 ? '↗' : diff < 0 ? '↘' : '→'
}

function trend7dClass(item) {
  if (item.predicted_mastery_7d == null) return ''
  const diff = item.predicted_mastery_7d - masteryPct(item)
  return diff > 0 ? 'trend-up' : diff < 0 ? 'trend-down' : ''
}

// DyGKT 7天轨迹折线图辅助函数
function trajectoryY(value) {
  // 将 0-100 的掌握度映射到 SVG viewBox 高度 24（上小下大，y轴反向）
  return 22 - (Math.max(0, Math.min(100, Number(value) || 0)) / 100) * 20
}

function trajectoryPoints(series) {
  if (!Array.isArray(series) || series.length === 0) return ''
  const step = 84 / (series.length - 1 || 1)
  return series
    .map((v, i) => `${(i * step).toFixed(1)},${trajectoryY(v).toFixed(1)}`)
    .join(' ')
}
</script>

<style scoped>
.weak-points-card {
  padding: 24px;
  background: var(--glass-bg-strong);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
}
.weak-points-card:hover {
  transform: var(--portrait-hover-lift, translateY(-2px));
  box-shadow: var(--shadow-float);
}

.section-header {
  display: flex; align-items: center; justify-content: space-between;
  padding-bottom: 14px; margin-bottom: 16px;
  border-bottom: 2px solid rgba(90, 127, 212, 0.1);
}
.section-title { font-size: 15px; font-weight: 600; color: var(--text-primary); font-family: var(--font-ui); }
.section-count {
  font-size: 11px; color: var(--text-tertiary);
  background: var(--glass-bg); padding: 2px 8px;
  border-radius: var(--r-full); border: 1px solid var(--glass-border);
}

.weak-list { display: flex; flex-direction: column; gap: 10px; }

.weak-item {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 12px 14px;
  background: var(--glass-bg);
  border: 1px solid var(--glass-border-lo);
  border-radius: var(--r-md);
  transition: border-color 0.15s, box-shadow 0.15s;
}
.weak-item:hover { border-color: var(--glass-border); box-shadow: 0 2px 8px rgba(0,0,0,0.06); }

.weak-rank {
  width: 26px; height: 26px; flex-shrink: 0; margin-top: 2px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%; font-size: 11px; font-weight: 700;
}
.rank-1       { background: rgba(245,158,11,0.2);  color: #d97706; }
.rank-2       { background: rgba(107,114,128,0.15); color: #6b7280; }
.rank-3       { background: rgba(180,83,9,0.12);   color: #b45309; }
.rank-default { background: var(--glass-bg);        color: var(--text-tertiary); }

.weak-info { flex: 1; min-width: 0; }

.weak-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.weak-name { font-size: 13px; font-weight: 600; color: var(--text-primary); }

.priority-tag {
  padding: 1px 7px; font-size: 10px; font-weight: 600;
  background: rgba(239,68,68,0.12); color: #dc2626;
  border-radius: var(--r-full);
}
.priority-tag.secondary { background: rgba(245,158,11,0.12); color: #d97706; }

.weak-meta {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  margin-top: 5px; font-size: 11px; color: var(--text-tertiary);
}
.meta-item { display: flex; align-items: center; gap: 3px; }
.meta-item strong { font-variant-numeric: tabular-nums; }

.predicted { color: #6366f1; }
.meta-arrow { font-weight: 700; }

.trend-up   { color: #16a34a; }
.trend-down { color: #dc2626; }

.weak-source {
  font-size: 11px; color: var(--text-tertiary);
  margin-top: 4px; font-style: italic;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}

.level-ok     { color: #16a34a; }
.level-warn   { color: #d97706; }
.level-danger { color: #dc2626; }

.weak-bar-wrap { flex: 0 0 64px; margin-top: 6px; }
.weak-bar {
  width: 100%; height: 6px;
  background: var(--portrait-bar-track, rgba(0,0,0,0.06));
  border-radius: var(--r-full); overflow: hidden;
}
.weak-bar-fill {
  height: 100%; border-radius: var(--r-full);
  transition: width 0.8s ease;
}
.weak-bar-fill.level-ok     { background: #22c55e; }
.weak-bar-fill.level-warn   { background: #f59e0b; }
.weak-bar-fill.level-danger { background: #ef4444; }

/* DyGKT 7天预测轨迹 */
.trajectory-wrap {
  display: flex; align-items: center; gap: 6px;
  margin-top: 7px; padding-top: 7px;
  border-top: 1px solid var(--glass-border-lo);
}
.trajectory-spark {
  flex: 0 0 84px; height: 24px;
  overflow: visible;
}
.trajectory-label {
  font-size: 10px; color: var(--text-tertiary);
  white-space: nowrap;
}

.weak-actions { display: flex; flex-direction: column; gap: 4px; flex-shrink: 0; }
.action-btn {
  width: 28px; height: 28px; padding: 5px;
  border: 1px solid var(--glass-border); border-radius: var(--r-sm);
  background: var(--glass-bg); color: var(--text-tertiary);
  cursor: pointer;
  transition: background 0.15s, color 0.15s, border-color 0.15s;
  display: flex; align-items: center; justify-content: center;
}
.action-btn:hover {
  background: rgba(99,102,241,0.1); color: #6366f1;
  border-color: rgba(99,102,241,0.3);
}
.action-btn svg { width: 14px; height: 14px; }

.skeleton-list { display: flex; flex-direction: column; gap: 10px; }
.skeleton-item {
  height: 72px; background: var(--glass-bg);
  border-radius: var(--r-md); animation: skeleton-pulse 1.4s ease-in-out infinite;
}
@keyframes skeleton-pulse { 0%, 100% { opacity: 0.5; } 50% { opacity: 1; } }

.empty-state {
  display: flex; flex-direction: column; align-items: center;
  gap: 10px; padding: 28px; color: #16a34a;
  font-size: 14px; font-weight: 500;
}
.empty-state svg { width: 32px; height: 32px; }
</style>
