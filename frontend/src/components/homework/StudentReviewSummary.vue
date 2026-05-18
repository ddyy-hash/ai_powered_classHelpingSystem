<template>
  <div class="review-card">
    <div class="review-card__header">
      <span class="review-card__eyebrow">Student Review</span>
      <h5>本次批改结果</h5>
    </div>

    <div v-if="grading" class="review-progress">
      <div class="review-progress__bar">
        <div class="review-progress__fill" :style="{ width: `${gradingProgress}%` }"></div>
      </div>
      <p class="review-progress__text">{{ gradingPhase || '正在批改中…' }}</p>
    </div>

    <div v-else-if="loading" class="review-empty">
      <p>正在读取这份作业的批改结果，请稍候…</p>
    </div>

    <div v-else-if="error" class="review-empty review-empty--error">
      <p>{{ error }}</p>
    </div>

    <template v-else-if="review">
      <div class="review-summary-grid">
        <div class="review-summary-grid__item">
          <span>得分</span>
          <strong :class="scoreToneClass">{{ review.scoreText }}</strong>
        </div>
        <div class="review-summary-grid__item">
          <span>问题数</span>
          <strong>{{ review.issueCount }}</strong>
        </div>
        <div class="review-summary-grid__item">
          <span>批改置信度</span>
          <strong>{{ formatConfidence(review.gradingConfidence) }}</strong>
        </div>
        <div class="review-summary-grid__item">
          <span>锚点置信度</span>
          <strong>{{ formatConfidence(review.anchorConfidence) }}</strong>
        </div>
      </div>

      <p class="review-summary__text">{{ review.summaryText }}</p>

      <div v-if="review.knowledgeTags?.length" class="review-tags">
        <span class="review-next__label">知识标签</span>
        <div class="review-tags__list">
          <span v-for="tag in review.knowledgeTags" :key="tag" class="review-tag">{{ tag }}</span>
        </div>
      </div>

      <div v-if="review.nextActions?.length" class="review-next">
        <span class="review-next__label">下一步建议</span>
        <ul>
          <li v-for="action in review.nextActions" :key="action">{{ action }}</li>
        </ul>
      </div>

      <div v-if="review.teacherActions?.length" class="review-next">
        <span class="review-next__label">教师动作</span>
        <ul>
          <li v-for="action in review.teacherActions" :key="action">{{ action }}</li>
        </ul>
      </div>
    </template>

    <div v-else class="review-empty">
      <p>这份作业还没有批改结果。点击下方按钮后，系统会生成总评、问题清单和批改产物。</p>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  review: {
    type: Object,
    default: null,
  },
  loading: {
    type: Boolean,
    default: false,
  },
  error: {
    type: String,
    default: '',
  },
  grading: {
    type: Boolean,
    default: false,
  },
  gradingProgress: {
    type: Number,
    default: 0,
  },
  gradingPhase: {
    type: String,
    default: '',
  },
})

const scoreToneClass = computed(() => {
  const score = props.review?.scoreValue
  // scoreValue 为 null 表示未评分，不应着色（显示中性）
  if (score == null) return ''
  if (score >= 90) return 'tone-excellent'
  if (score >= 75) return 'tone-good'
  if (score >= 60) return 'tone-medium'
  return 'tone-poor'
})

function formatConfidence(value) {
  // null/undefined → N/A（字段根本不存在，如纯文本作业无锚点置信度）
  if (value == null) return 'N/A'
  const numeric = Number(value)
  // NaN 或负数也视为无效；0 是合法置信度（极低但有效），正常显示 0%
  if (Number.isNaN(numeric) || numeric < 0) return 'N/A'
  return `${(numeric * 100).toFixed(0)}%`
}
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

.review-card__eyebrow,
.review-next__label {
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

.review-progress {
  margin-top: 14px;
}

.review-progress__bar {
  width: 100%;
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.08);
}

.review-progress__fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #007aff, #34c759);
  transition: width 220ms ease;
}

.review-progress__text,
.review-summary__text,
.review-empty p,
.review-next li {
  margin: 12px 0 0;
  color: rgba(60, 60, 67, 0.8);
  line-height: 1.7;
}

.review-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.review-summary-grid__item {
  padding: 12px;
  border-radius: 12px;
  background: rgba(0, 122, 255, 0.06);
}

.review-summary-grid__item span {
  display: block;
  margin-bottom: 6px;
  color: rgba(60, 60, 67, 0.6);
  font-size: 12px;
}

.review-summary-grid__item strong {
  font-size: 24px;
  line-height: 1;
}

.tone-excellent { color: #16a34a; }
.tone-good { color: #2563eb; }
.tone-medium { color: #d97706; }
.tone-poor { color: #dc2626; }

.review-next {
  margin-top: 14px;
}

.review-tags {
  margin-top: 14px;
}

.review-tags__list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.review-tag {
  padding: 6px 10px;
  border-radius: 999px;
  background: rgba(0, 122, 255, 0.08);
  color: #2563eb;
  font-size: 12px;
  font-weight: 600;
}

.review-next ul {
  padding-left: 18px;
  margin: 8px 0 0;
}

.review-empty--error p {
  color: #dc2626;
}

@media (max-width: 768px) {
  .review-summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
