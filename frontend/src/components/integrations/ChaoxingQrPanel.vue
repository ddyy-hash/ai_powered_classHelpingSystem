<script setup>
import { computed } from 'vue'

const props = defineProps({
  enabled: { type: Boolean, default: true },
  userLabel: { type: String, default: '' },
  summary: { type: Object, default: () => ({}) },
  qrSession: { type: Object, default: null },
  qrLoading: { type: Boolean, default: false },
  qrPolling: { type: Boolean, default: false },
  qrError: { type: String, default: '' },
  qrCountdownLabel: { type: String, default: '' },
  statusLabel: { type: String, default: '' },
  testing: { type: Boolean, default: false },
  syncing: { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:enabled',
  'save',
  'start-qr',
  'test',
  'sync',
])

const qrImageSrc = computed(() => props.qrSession?.qrDataUrl || props.qrSession?.qrUrl || '')

const sessionHint = computed(() => {
  if (props.summary?.hasSession) {
    return props.summary?.sessionBoundAt
      ? `已绑定长期会话，绑定时间 ${props.summary.sessionBoundAt}`
      : '已绑定长期会话'
  }
  return '尚未绑定长期会话'
})

const qrStateLabel = computed(() => {
  if (!props.qrSession) return '未生成二维码'
  if (props.qrSession.state === 'confirmed') return '扫码确认成功'
  if (props.qrSession.state === 'expired') return '二维码已失效'
  if (props.qrPolling && props.qrCountdownLabel) {
    return `等待手机扫码确认（剩余 ${props.qrCountdownLabel}）`
  }
  return props.qrPolling ? '等待手机扫码确认' : '二维码已生成'
})
</script>

<template>
  <div class="workspace-stack">
    <label class="integration-switch">
      <input :checked="enabled" type="checkbox" @change="emit('update:enabled', $event.target.checked)" />
      <span>启用超星学习通平台</span>
    </label>

    <div class="notice-box">
      <strong>当前平台用户</strong>
      <p>{{ userLabel || '未获取到当前登录账号' }}</p>
      <p>{{ sessionHint }}</p>
    </div>

    <div class="workspace-grid columns-2">
      <div class="resource-item qr-card">
        <h4>扫码绑定</h4>
        <p>扫码一次后，会把超星登录态长期绑定到当前平台用户，后续测试连接与同步课程都会复用这份会话。</p>

        <div v-if="qrImageSrc" class="qr-preview">
          <img :src="qrImageSrc" alt="超星扫码登录二维码" class="qr-preview__image" />
        </div>
        <div v-else class="qr-preview qr-preview--empty">
          <span>点击下方按钮生成二维码</span>
        </div>

        <p class="qr-status">{{ qrStateLabel }}</p>
        <p v-if="qrError" class="qr-error">{{ qrError }}</p>

        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="qrLoading" @click="emit('start-qr')">
            {{ qrLoading ? '生成中...' : qrImageSrc ? '重新获取二维码' : '生成二维码' }}
          </button>
        </div>
      </div>

      <div class="resource-item">
        <h4>连接状态</h4>
        <p>当前状态：{{ statusLabel }}</p>
        <p v-if="summary?.authMode === 'qr'">认证方式：扫码长期会话</p>
        <p v-if="summary?.accountName">账号姓名：{{ summary.accountName }}</p>
        <p v-if="summary?.schoolName">所属学校：{{ summary.schoolName }}</p>
        <p v-if="summary?.lastTestAt">最近测试：{{ summary.lastTestAt }}</p>
        <p v-if="summary?.lastError">最近错误：{{ summary.lastError }}</p>
      </div>
    </div>

    <div class="hero-actions">
      <button type="button" class="btn-secondary" @click="emit('save')">保存设置</button>
      <button type="button" class="btn-secondary" :disabled="!summary?.hasSession || testing" @click="emit('test')">
        {{ testing ? '测试中...' : '测试连接' }}
      </button>
      <button type="button" class="btn-secondary" :disabled="!summary?.hasSession || syncing" @click="emit('sync')">
        {{ syncing ? '同步中...' : '同步课程' }}
      </button>
    </div>

    <div
      v-if="summary?.courseCount || summary?.lastTestStatus !== 'not_tested' || summary?.lastError"
      class="workspace-stack"
    >
      <div class="workspace-grid columns-2">
        <div class="resource-item">
          <h4>同步概览</h4>
          <p>课程数：{{ summary.courseCount || 0 }} 门</p>
          <p>班级数：{{ summary.classCount || 0 }} 个</p>
          <p>学生数：{{ summary.studentCount || 0 }} 人</p>
          <p v-if="summary?.lastSyncAt">最近同步：{{ summary.lastSyncAt }}</p>
        </div>
        <div class="resource-item">
          <h4>会话信息</h4>
          <p>会话状态：{{ summary?.hasSession ? '已绑定' : '未绑定' }}</p>
          <p v-if="summary?.sessionBoundAt">绑定时间：{{ summary.sessionBoundAt }}</p>
          <p v-if="summary?.displayName">展示名称：{{ summary.displayName }}</p>
        </div>
      </div>

      <div class="resource-list">
        <article
          v-for="course in (summary?.courses || []).slice(0, 4)"
          :key="course.course_id || course.id"
          class="resource-item"
        >
          <h4>{{ course.course_name || course.title || '未识别课程' }}</h4>
          <p>
            {{ course.class_name || course.className || '未识别班级' }}
            ·
            {{ course.teacher_name || course.teacherName || summary?.accountName || '未识别教师' }}
          </p>
          <p v-if="course.student_count || course.studentCount">
            班级人数 {{ course.student_count || course.studentCount }} 人
          </p>
          <div class="meta-row">
            <a
              v-if="course.course_url || course.courseUrl"
              :href="course.course_url || course.courseUrl"
              target="_blank"
              rel="noreferrer"
              class="link-inline"
            >
              打开超星课程 ->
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
