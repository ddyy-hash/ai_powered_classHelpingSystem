<template>
  <div class="review-card">
    <div class="review-card__header">
      <span class="review-card__eyebrow">Issues</span>
      <h5>问题清单</h5>
    </div>

    <div v-if="loading" class="review-empty">
      <p>正在整理问题清单…</p>
    </div>

    <div v-else-if="error" class="review-empty review-empty--error">
      <p>{{ error }}</p>
    </div>

    <template v-else-if="issues.length || evidenceChain.length">
      <div v-if="issues.length" class="issues-list">
        <article v-for="issue in issues" :key="issue.id" class="issue-item">
          <div class="issue-item__head">
            <strong>{{ issue.title }}</strong>
            <span class="issue-item__location">{{ issue.location }}</span>
          </div>
          <p><span>原因：</span>{{ issue.reason }}</p>
          <p><span>建议：</span>{{ issue.suggestion }}</p>
        </article>
      </div>

      <div v-if="evidenceChain.length" class="issues-evidence">
        <div class="review-card__header">
          <span class="review-card__eyebrow">Evidence Chain</span>
          <h5>证据链</h5>
        </div>
        <div class="issues-list">
          <article v-for="(item, idx) in evidenceChain" :key="item.evidence_id || `evidence-${idx}`" class="issue-item">
            <div class="issue-item__head">
              <strong>{{ item.knowledge_point || item.label }}</strong>
              <span class="issue-item__location">{{ item.source }}</span>
            </div>
            <p><span>证据：</span>{{ item.reason || item.content || '—' }}</p>
          </article>
        </div>
      </div>
    </template>

    <div v-else class="review-empty">
      <p>当前没有可展示的问题清单。批改完成后，这里会列出每一条问题的原因和修改建议。</p>
    </div>
  </div>
</template>

<script setup>
defineProps({
  issues: {
    type: Array,
    default: () => [],
  },
  loading: {
    type: Boolean,
    default: false,
  },
  error: {
    type: String,
    default: '',
  },
  evidenceChain: {
    type: Array,
    default: () => [],
  },
})
</script>

<style scoped>
.review-card {
  padding: 16px;
  border: 1px solid rgba(0, 0, 0, 0.08);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.8);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.05);
}

.review-card__header {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.review-card__eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(60, 60, 67, 0.55);
}

.review-card__header h5 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: #1d1d1f;
}

.issues-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 14px;
}

.issue-item {
  padding: 12px;
  border-radius: 12px;
  background: rgba(245, 245, 247, 0.85);
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.issue-item__head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: center;
  margin-bottom: 8px;
}

.issue-item__head strong {
  font-size: 14px;
  color: #1d1d1f;
}

.issue-item__location {
  flex-shrink: 0;
  font-size: 12px;
  color: #2563eb;
  font-weight: 600;
}

.issue-item p,
.review-empty p {
  margin: 6px 0 0;
  color: rgba(60, 60, 67, 0.8);
  line-height: 1.7;
}

.issue-item p span {
  color: rgba(60, 60, 67, 0.58);
  font-weight: 600;
}

.review-empty--error p {
  color: #dc2626;
}

.issues-evidence {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid rgba(0, 0, 0, 0.08);
}
</style>
