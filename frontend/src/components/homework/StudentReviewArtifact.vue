<template>
  <div class="review-card">
    <div class="review-card__header">
      <span class="review-card__eyebrow">Artifact</span>
      <h5>批改产物</h5>
    </div>

    <div v-if="loading" class="review-empty">
      <p>正在检查批改产物...</p>
    </div>

    <div v-else-if="error" class="review-empty review-empty--error">
      <p>{{ error }}</p>
    </div>

    <div v-else-if="!review" class="review-empty">
      <p>这里会显示批改后的文档或图片结果。</p>
    </div>

    <template v-else-if="review.isImageArtifact && review.previewUrl">
      <div class="artifact-image-wrap">
        <img :src="review.previewUrl" alt="批改后的作业图片" class="artifact-image" />
      </div>
      <p class="artifact-note">图片作业会直接展示定位后的批注与错误标记。</p>
    </template>

    <template v-else-if="review.hasArtifact">
      <div class="artifact-document">
        <strong>{{ review.gradedFilename || '带批注结果文件' }}</strong>
        <p>文档批改结果已经生成，可以下载批注版本进行逐项修改。</p>
        <div class="artifact-download-row">
          <a
            v-if="review.nativeAnnotationUrl"
            :href="review.nativeAnnotationUrl"
            download
            class="artifact-dl-btn artifact-dl-btn--native"
            title="下载可编辑的 Word 批注版（教师评语可直接修改）"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
              <polyline points="7 10 12 15 17 10"/>
              <line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            Word 批注版
          </a>
          <a
            v-if="review.burnedOverlayUrl"
            :href="review.burnedOverlayUrl"
            download
            class="artifact-dl-btn artifact-dl-btn--burned"
            title="下载 PDF 烧录版（批注已嵌入，任意设备可查看）"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
              <polyline points="7 10 12 15 17 10"/>
              <line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            PDF 烧录版
          </a>
          <span v-if="!review.nativeAnnotationUrl && !review.burnedOverlayUrl" class="artifact-dl-hint">
            下载链接生成中，请稍候…
          </span>
        </div>
      </div>
    </template>

    <div v-else class="review-empty">
      <p>当前还没有可下载的批改产物。完成批改后，这里会显示对应的文档或图片结果。</p>
    </div>

    <div v-if="review?.annotationObjects?.length" class="annotation-panel">
      <div class="annotation-panel__header">
        <span class="annotation-panel__title">定位批注</span>
        <span class="annotation-panel__count">{{ review.annotationObjects.length }}</span>
      </div>
      <div class="annotation-list">
        <article v-for="item in review.annotationObjects" :key="item.id" class="annotation-item">
          <div class="annotation-item__meta">
            <strong class="annotation-item__qnum">Q{{ item.questionNumber || item.questionId || '?' }}</strong>
            <span class="annotation-item__page">P{{ item.page + 1 }}</span>
            <span class="annotation-item__type">{{ item.issueType }}</span>
            <span class="annotation-item__conf">{{ formatConfidence(item.confidence) }}</span>
          </div>
          <p class="annotation-item__body">{{ item.body }}</p>
          <p v-if="item.evidenceText" class="annotation-item__evidence">{{ item.evidenceText }}</p>
          <div class="annotation-item__bbox">
            <span><span class="bbox-label">Anchor  </span>{{ formatBbox(item.anchorBBox) }}</span>
            <span><span class="bbox-label">Evidence</span>{{ formatBbox(item.evidenceBBox) }}</span>
          </div>
        </article>
      </div>
    </div>
  </div>
</template>

<script setup>
function formatBbox(bbox = []) {
  if (!Array.isArray(bbox) || bbox.length !== 4) return 'N/A'
  return bbox.map(value => Number(value).toFixed(2)).join(', ')
}

function formatConfidence(value) {
  if (Number.isNaN(Number(value))) return 'Confidence N/A'
  return `Confidence ${(Number(value) * 100).toFixed(0)}%`
}

defineProps({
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
  margin-bottom: 14px;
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

.artifact-image-wrap {
  overflow: hidden;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: rgba(245, 245, 247, 0.7);
}

.artifact-image {
  display: block;
  width: 100%;
  height: auto;
}

.artifact-document strong {
  display: block;
  color: #1d1d1f;
  font-size: 14px;
  /* 防止长文件名撑开面板 */
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.artifact-download-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.artifact-dl-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 14px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  text-decoration: none;
  cursor: pointer;
  transition: opacity 0.15s, transform 0.1s;
}

.artifact-dl-btn:hover {
  opacity: 0.85;
  transform: translateY(-1px);
}

.artifact-dl-btn--native {
  background: rgba(0, 122, 255, 0.1);
  color: #007aff;
  border: 1px solid rgba(0, 122, 255, 0.2);
}

.artifact-dl-btn--burned {
  background: rgba(255, 59, 48, 0.08);
  color: #c0392b;
  border: 1px solid rgba(255, 59, 48, 0.18);
}

.artifact-dl-hint {
  font-size: 12px;
  color: rgba(60, 60, 67, 0.55);
  align-self: center;
}

.artifact-document p,
.artifact-note,
.review-empty p {
  margin: 10px 0 0;
  color: rgba(60, 60, 67, 0.8);
  line-height: 1.7;
}

.annotation-panel {
  margin-top: 16px;
  border-top: 1px solid rgba(0, 0, 0, 0.08);
  padding-top: 16px;
}

.annotation-panel__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.annotation-panel__title {
  font-size: 13px;
  font-weight: 700;
  color: #1d1d1f;
}

.annotation-panel__count {
  font-size: 12px;
  color: rgba(60, 60, 67, 0.6);
}

.annotation-list {
  display: grid;
  gap: 10px;
}

.annotation-item {
  border: 1px solid rgba(0, 0, 0, 0.08);
  border-radius: 12px;
  padding: 12px;
  background: rgba(250, 250, 252, 0.85);
}

.annotation-item__meta {
  display: grid;
  grid-template-columns: auto 1fr 1fr auto;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: rgba(60, 60, 67, 0.68);
}

.annotation-item__qnum {
  font-weight: 700;
  color: #1d1d1f;
  white-space: nowrap;
}

.annotation-item__page,
.annotation-item__type {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.annotation-item__conf {
  white-space: nowrap;
  text-align: right;
}

.annotation-item__body {
  margin: 8px 0 0;
  color: #1d1d1f;
  line-height: 1.6;
}

.annotation-item__evidence {
  margin: 8px 0 0;
  font-size: 12px;
  color: rgba(60, 60, 67, 0.8);
}

.annotation-item__bbox {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 8px;
  font-size: 11px;
  color: rgba(60, 60, 67, 0.62);
  font-family: ui-monospace, 'SF Mono', Menlo, monospace;
}

.bbox-label {
  display: inline-block;
  width: 5.5em;   /* "Evidence" 宽度，让坐标列对齐 */
  color: rgba(60, 60, 67, 0.45);
  flex-shrink: 0;
}

.review-empty--error p {
  color: #dc2626;
}
</style>
