<script setup>
import { computed } from 'vue'

const props = defineProps({
  enabled:          { type: Boolean, default: true },
  userLabel:        { type: String,  default: '' },
  summary:          { type: Object,  default: () => ({}) },
  qrSession:        { type: Object,  default: null },
  qrLoading:        { type: Boolean, default: false },
  qrPolling:        { type: Boolean, default: false },
  qrError:          { type: String,  default: '' },
  qrCountdownLabel: { type: String,  default: '' },
  statusLabel:      { type: String,  default: '' },
  syncing:          { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:enabled',
  'save',
  'start-qr',
  'sync',
])

const sessionHint = computed(() => {
  if (props.summary?.hasSession) {
    return props.summary?.sessionBoundAt
      ? `已绑定长期会话 · 绑定时间 ${props.summary.sessionBoundAt}`
      : '已绑定长期会话'
  }
  return '尚未绑定长期会话'
})

const qrStateLabel = computed(() => {
  if (!props.qrSession) return '未生成二维码'
  if (props.qrSession.state === 'confirmed') return '扫码确认成功'
  if (props.qrSession.state === 'expired')   return 'MOOC 二维码已失效'
  if (props.qrPolling && props.qrCountdownLabel)
    return `等待中国大学 MOOC App 扫码确认（剩余 ${props.qrCountdownLabel}）`
  return props.qrPolling ? '等待中国大学 MOOC App 扫码确认' : '二维码已生成'
})
</script>

<template>
  <div class="workspace-stack">
    <label class="integration-switch">
      <input :checked="enabled" type="checkbox" @change="emit('update:enabled', $event.target.checked)" />
      <span>启用中国大学 MOOC 平台</span>
    </label>

    <div class="notice-box">
      <strong>当前平台用户</strong>
      <p>{{ userLabel || '未获取到当前登录账号' }}</p>
      <p>{{ sessionHint }}</p>
    </div>

    <div class="workspace-grid columns-2">
      <div class="resource-item qr-card">
        <h4>扫码绑定</h4>
        <p>请用中国大学 MOOC App 扫码一次，系统会把登录态长期绑定到当前平台用户，后续同步课程将直接复用这份会话。</p>

        <div v-if="qrSession?.qrDataUrl || qrSession?.qrUrl" class="qr-preview">
          <img :src="qrSession.qrDataUrl || qrSession.qrUrl" alt="中国大学 MOOC 扫码登录二维码" class="qr-preview__image" />
        </div>
        <div v-else class="qr-preview qr-preview--empty">
          <span>点击下方按钮生成二维码</span>
        </div>

        <p class="qr-status">{{ qrStateLabel }}</p>
        <p v-if="qrError" class="qr-error">{{ qrError }}</p>

        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="qrLoading" @click="emit('start-qr')">
            {{ qrLoading ? '生成中…' : (qrSession?.qrDataUrl || qrSession?.qrUrl) ? '重新获取二维码' : '生成二维码' }}
          </button>
        </div>
      </div>

      <div class="resource-item">
        <h4>连接状态</h4>
        <p>当前状态：{{ statusLabel }}</p>
        <p v-if="summary?.authMode === 'qr'">认证方式：扫码长期会话</p>
        <p v-if="summary?.syncedLoginId">最近同步账号：{{ summary.syncedLoginId }}</p>
        <p v-if="summary?.syncedOpenUid">openUid：{{ summary.syncedOpenUid }}</p>
        <p v-if="summary?.updatedAt">最近同步：{{ summary.updatedAt }}</p>
        <p v-if="summary?.lastError">最近错误：{{ summary.lastError }}</p>
      </div>
    </div>

    <div class="hero-actions">
      <button type="button" class="btn-secondary" @click="emit('save')">保存设置</button>
      <button type="button" class="btn-secondary" :disabled="!summary?.hasSession || syncing" @click="emit('sync')">
        {{ syncing ? '同步中…' : '同步课程' }}
      </button>
    </div>

    <div
      v-if="summary?.courseCount || summary?.hasSession || summary?.lastError"
      class="workspace-stack"
    >
      <div class="workspace-grid columns-2">
        <div class="resource-item">
          <h4>同步概览</h4>
          <p>课程数：{{ summary.courseCount || 0 }} 门</p>
          <p>平均学习进度：{{ summary.averageProgress || 0 }}%</p>
          <p>平均成绩：{{ summary.averageScore || 0 }} 分</p>
          <p v-if="summary?.updatedAt">最近同步：{{ summary.updatedAt }}</p>
        </div>
        <div class="resource-item">
          <h4>会话信息</h4>
          <p>会话状态：{{ summary?.hasSession ? '已绑定' : '未绑定' }}</p>
          <p v-if="summary?.sessionBoundAt">绑定时间：{{ summary.sessionBoundAt }}</p>
          <p v-if="summary?.teacherStats?.studentCountPosition !== undefined">
            教师侧班级位置：{{ summary.teacherStats.studentCountPosition }}
          </p>
        </div>
      </div>

      <div class="resource-list">
        <article
          v-for="course in (summary?.courses || []).slice(0, 4)"
          :key="course.course_id || course.id"
          class="resource-item"
        >
          <h4>{{ course.course_name || course.title || '未知课程' }}</h4>
          <p>学习进度 {{ course.progress || 0 }}% · 成绩 {{ course.score || 0 }} 分</p>
          <div class="meta-row">
            <a
              v-if="course.launch_url || course.launchUrl"
              :href="course.launch_url || course.launchUrl"
              target="_blank"
              rel="noreferrer"
              class="link-inline"
            >
              打开 MOOC 课程 →
            </a>
          </div>
        </article>
      </div>
    </div>
  </div>
</template>

<style scoped>
.qr-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.qr-preview {
  min-height: 240px;
  display: grid;
  place-items: center;
  border-radius: 18px;
  border: 1px dashed rgba(15, 23, 42, 0.12);
  background: rgba(248, 250, 252, 0.8);
}

.qr-preview--empty {
  color: var(--text-secondary);
}

.qr-preview__image {
  width: min(240px, 100%);
  height: auto;
  display: block;
}

.qr-status {
  color: var(--text-secondary);
}

.qr-error {
  color: #dc2626;
}
</style>
