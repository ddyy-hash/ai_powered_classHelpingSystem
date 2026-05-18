<template>
  <div class="ai-suggestions-card portrait-card">
    <div class="section-header">
      <span class="section-title">全局诊断与学习建议</span>
      <span class="ai-badge">AI 生成</span>
    </div>

    <div v-if="loading" class="skeleton-list">
      <div v-for="i in 3" :key="i" class="skeleton-item" />
    </div>

    <ul v-else-if="suggestions.length" class="suggestion-list">
      <li
        v-for="(item, index) in suggestions"
        :key="index"
        class="suggestion-item"
      >
        <span class="suggestion-index">{{ index + 1 }}</span>
        <span class="suggestion-content" v-html="itemContent(item)" />
      </li>
    </ul>

    <div v-else class="empty-state">
      <span>完成更多学习记录后，AI 将为你生成个性化建议</span>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  suggestions: {
    type: Array,
    default: () => []
  },
  loading: { type: Boolean, default: false }
})

function itemContent(item) {
  if (typeof item === 'string') return item
  return item.content || ''
}
</script>

<style scoped>
.ai-suggestions-card {
  padding: 28px;
  background: var(--glass-bg-strong);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-card);
  transition: transform var(--transition-standard), box-shadow var(--transition-standard);
}

.ai-suggestions-card:hover {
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

.ai-badge {
  padding: 3px 10px;
  font-size: 11px;
  font-weight: 600;
  background: var(--portrait-gradient);
  color: #fff;
  border-radius: var(--r-full);
}

.suggestion-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.suggestion-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  background: var(--portrait-gradient-soft);
  padding: 16px 18px;
  border-radius: var(--r-md);
  border-left: 4px solid var(--portrait-accent-border);
  position: relative;
  transition: all var(--t-base) var(--ease-out);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.suggestion-item::before {
  content: '';
  position: absolute;
  left: -4px;
  top: 0;
  height: 100%;
  width: 4px;
  background: var(--portrait-gradient);
  border-radius: 2px;
}

.suggestion-item:hover {
  transform: translateX(5px);
  background: rgba(90, 127, 212, 0.1);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.08);
}

.suggestion-index {
  flex-shrink: 0;
  width: 22px;
  height: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--portrait-gradient);
  color: #fff;
  border-radius: var(--r-full);
  font-size: 11px;
  font-weight: 700;
  margin-top: 1px;
}

.suggestion-content {
  flex: 1;
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.65;
}

/* 骨架屏 */
.skeleton-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.skeleton-item {
  height: 60px;
  background: var(--glass-bg);
  border-radius: var(--r-md);
  animation: skeleton-pulse 1.4s ease-in-out infinite;
}

@keyframes skeleton-pulse {
  0%, 100% { opacity: 0.5; }
  50% { opacity: 1; }
}

.empty-state {
  text-align: center;
  padding: 32px;
  color: var(--text-tertiary);
  font-size: 14px;
  line-height: 1.6;
}
</style>
