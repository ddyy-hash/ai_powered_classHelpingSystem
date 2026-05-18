<script setup>
import { computed } from 'vue'

import PanelCard from '@/components/ui/PanelCard.vue'
import {
  DINGTALK_DEFAULT_TEMPLATES,
  DINGTALK_EVENT_OPTIONS,
  DINGTALK_MODE_OPTIONS,
  DINGTALK_TEMPLATE_META,
} from '@/utils/platformConfig'

const form = defineModel({ required: true })

const props = defineProps({
  platformName: {
    type: String,
    default: '钉钉',
  },
  isAdmin: {
    type: Boolean,
    default: false,
  },
  userOptions: {
    type: Array,
    default: () => [],
  },
  selectedUserId: {
    type: String,
    default: '',
  },
  selectedUser: {
    type: Object,
    default: null,
  },
  usersLoading: {
    type: Boolean,
    default: false,
  },
  bindingMeta: {
    type: Object,
    default: () => ({}),
  },
  deliveryLogs: {
    type: Array,
    default: () => [],
  },
  logsLoading: {
    type: Boolean,
    default: false,
  },
  appAuthUrl: {
    type: String,
    default: '',
  },
  saving: {
    type: Boolean,
    default: false,
  },
  testing: {
    type: Boolean,
    default: false,
  },
  syncing: {
    type: Boolean,
    default: false,
  },
  deleting: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits([
  'save',
  'test',
  'sync',
  'refresh-logs',
  'generate-auth-url',
  'sync-org',
  'delete-binding',
  'update:selectedUserId',
])

const isAppMode = computed(() => form.value.mode === 'app')
const selectedUserIdProxy = computed({
  get: () => props.selectedUserId,
  set: (value) => emit('update:selectedUserId', value),
})
const templateCards = computed(() =>
  DINGTALK_TEMPLATE_META.map((item) => ({
    ...item,
    value: form.value.message_templates?.[item.key] || DINGTALK_DEFAULT_TEMPLATES[item.key],
  })),
)

function updateTemplate(key, field, value) {
  form.value.message_templates = {
    ...form.value.message_templates,
    [key]: {
      ...(form.value.message_templates?.[key] || DINGTALK_DEFAULT_TEMPLATES[key]),
      [field]: value,
    },
  }
}
</script>

<template>
  <PanelCard
    :title="`${platformName} 绑定`"
    subtitle="按用户隔离保存钉钉配置，管理员可代管其他用户；敏感字段只展示掩码，留空即保留现有绑定。"
    tone="accent"
  >
    <div class="dingtalk-panel">
      <div v-if="isAdmin" class="scope-card">
        <div class="scope-card__header">
          <strong>代管用户</strong>
          <span>{{ usersLoading ? '正在加载用户列表…' : '管理员可以代管其他用户的钉钉绑定' }}</span>
        </div>
        <div class="scope-card__row">
          <select v-model="selectedUserIdProxy" class="scope-card__select">
            <option v-for="user in userOptions" :key="user.id" :value="user.id">
              {{ user.username }} · {{ user.role }}
            </option>
          </select>
          <span class="scope-card__meta">
            {{ selectedUser?.email || '未选择用户' }}
          </span>
        </div>
      </div>

      <div class="binding-summary">
        <article class="summary-card">
          <span class="summary-card__label">当前来源</span>
          <strong>{{ bindingMeta.sourceLabel || '未绑定' }}</strong>
          <p v-if="bindingMeta.updatedAt">最近更新：{{ bindingMeta.updatedAt }}</p>
          <p v-else>尚未保存</p>
        </article>
        <article class="summary-card">
          <span class="summary-card__label">Webhook</span>
          <strong>{{ bindingMeta.webhookLabel || '未绑定' }}</strong>
          <p>{{ bindingMeta.hasWebhookUrl ? '已绑定' : '未绑定' }}</p>
        </article>
        <article class="summary-card">
          <span class="summary-card__label">加签 Secret</span>
          <strong>{{ bindingMeta.secretLabel || '未绑定' }}</strong>
          <p>{{ bindingMeta.hasSignSecret ? '已绑定' : '未绑定' }}</p>
        </article>
      </div>

      <div v-if="bindingMeta.source === 'system'" class="notice-box">
        <strong>当前正在使用系统兜底配置</strong>
        <p>如果你现在保存，会为当前用户写入一份独立的钉钉绑定，不再与系统默认共用。</p>
      </div>

      <div class="form-grid columns-2">
        <div class="field-block">
          <label>接入模式</label>
          <select v-model="form.mode">
            <option v-for="option in DINGTALK_MODE_OPTIONS" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </div>

        <div class="field-block">
          <label>启用状态</label>
          <label class="integration-switch">
            <input v-model="form.enabled" type="checkbox" />
            <span>启用当前用户的钉钉绑定</span>
          </label>
        </div>
      </div>

      <div v-if="!isAppMode" class="workspace-stack">
        <div class="form-grid columns-2">
          <div class="field-block">
            <label>Webhook URL</label>
            <input
              v-model="form.webhook_url"
              type="text"
              placeholder="已绑定则可留空，覆盖时重新输入完整 webhook"
            />
          </div>

          <div class="field-block">
            <label>加签 Secret</label>
            <input
              v-model="form.sign_secret"
              type="password"
              placeholder="已绑定则可留空，覆盖时重新输入 SEC..."
            />
          </div>
        </div>

        <div class="form-grid columns-2">
          <div class="field-block">
            <label>关键词</label>
            <input v-model="form.keyword" type="text" placeholder="未启用关键词时可留空" />
          </div>

          <div class="field-block">
            <label>说明</label>
            <input value="机器人模式适合测试消息、同步摘要和自动通知。" type="text" readonly />
          </div>
        </div>

        <div class="field-block">
          <label>自动通知事件</label>
          <div class="event-pills">
            <label v-for="item in DINGTALK_EVENT_OPTIONS" :key="item.value" class="event-pill">
              <input v-model="form.notification_events" type="checkbox" :value="item.value" />
              <span>
                {{ item.label }}
                <small>{{ item.description }}</small>
              </span>
            </label>
          </div>
        </div>

        <div class="form-grid columns-2">
          <div class="field-block">
            <label>最大重试次数</label>
            <input v-model.number="form.retry_policy.max_attempts" type="number" min="1" step="1" />
          </div>

          <div class="field-block">
            <label>基础重试间隔（秒）</label>
            <input v-model.number="form.retry_policy.base_delay_seconds" type="number" min="0" step="0.5" />
          </div>
        </div>

        <div class="workspace-stack">
          <div v-for="item in templateCards" :key="item.key" class="template-card">
            <div class="template-card__header">
              <strong>{{ item.label }}</strong>
              <p>{{ item.description }}</p>
            </div>

            <div class="field-block">
              <label>标题模板</label>
              <input
                :value="item.value.title"
                type="text"
                @input="updateTemplate(item.key, 'title', $event.target.value)"
              />
            </div>

            <div class="field-block">
              <label>正文模板</label>
              <textarea
                :value="item.value.text"
                rows="4"
                @input="updateTemplate(item.key, 'text', $event.target.value)"
              />
            </div>
          </div>
        </div>

        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="saving || deleting" @click="emit('save')">
            {{ saving ? '保存中…' : '保存绑定' }}
          </button>
          <button type="button" class="btn-secondary" :disabled="testing || saving" @click="emit('test')">
            {{ testing ? '发送中…' : '发送测试消息' }}
          </button>
          <button type="button" class="btn-secondary" :disabled="syncing || saving" @click="emit('sync')">
            {{ syncing ? '发送中…' : '发送同步摘要' }}
          </button>
          <button type="button" class="btn-secondary" :disabled="deleting" @click="emit('delete-binding')">
            {{ deleting ? '删除中…' : '删除用户绑定' }}
          </button>
        </div>
      </div>

      <div v-else class="workspace-stack">
        <div class="form-grid columns-2">
          <div class="field-block">
            <label>AppKey</label>
            <input v-model="form.app_key" type="text" placeholder="已绑定则可留空，覆盖时重新输入" />
          </div>

          <div class="field-block">
            <label>AppSecret</label>
            <input v-model="form.app_secret" type="password" placeholder="已绑定则可留空，覆盖时重新输入" />
          </div>
        </div>

        <div class="form-grid columns-2">
          <div class="field-block">
            <label>AgentId</label>
            <input v-model="form.agent_id" type="text" placeholder="123456" />
          </div>

          <div class="field-block">
            <label>回调地址</label>
            <input
              v-model="form.callback_url"
              type="text"
              placeholder="https://your-domain.example.com/api/v1/adapt/gateway/dingtalk/app/callback/events"
            />
          </div>
        </div>

        <div class="form-grid columns-2">
          <div class="field-block">
            <label>事件 Token</label>
            <input v-model="form.event_token" type="password" placeholder="已绑定则可留空，覆盖时重新输入" />
          </div>

          <div class="field-block">
            <label>AES Key</label>
            <input v-model="form.aes_key" type="password" placeholder="已绑定则可留空，覆盖时重新输入" />
          </div>
        </div>

        <div class="notice-box">
          <strong>企业应用 V2 仍然是骨架能力</strong>
          <p>现在已经支持按用户隔离保存参数、生成免登地址和触发组织架构同步占位任务，后续再接真实回调签名与组织数据同步。</p>
        </div>

        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="saving || deleting" @click="emit('save')">
            {{ saving ? '保存中…' : '保存绑定' }}
          </button>
          <button type="button" class="btn-secondary" @click="emit('generate-auth-url')">
            生成免登地址
          </button>
          <button type="button" class="btn-secondary" @click="emit('sync-org')">
            同步组织架构
          </button>
          <button type="button" class="btn-secondary" :disabled="deleting" @click="emit('delete-binding')">
            {{ deleting ? '删除中…' : '删除用户绑定' }}
          </button>
        </div>

        <div v-if="appAuthUrl" class="field-block">
          <label>免登地址预览</label>
          <textarea :value="appAuthUrl" rows="4" readonly />
        </div>
      </div>

      <div class="logs-section">
        <div class="logs-section__header">
          <div>
            <strong>当前用户最近发送日志</strong>
            <p>测试消息、同步摘要和自动通知都会写入这里，管理员代管时只看目标用户的日志。</p>
          </div>
          <button type="button" class="btn-secondary" @click="emit('refresh-logs')">
            刷新日志
          </button>
        </div>

        <div v-if="logsLoading" class="logs-empty">正在加载发送日志…</div>
        <div v-else-if="!deliveryLogs.length" class="logs-empty">暂时还没有发送记录。</div>
        <div v-else class="logs-list">
          <article
            v-for="item in deliveryLogs"
            :key="`${item.created_at}-${item.event_type}-${item.attempts}`"
            class="log-card"
          >
            <div class="log-card__top">
              <strong>{{ item.title || item.event_type }}</strong>
              <span :class="['log-status', item.success ? 'success' : 'failed']">
                {{ item.success ? '成功' : '失败' }}
              </span>
            </div>
            <p class="log-card__meta">
              事件：{{ item.event_type }} · 尝试次数：{{ item.attempts || 1 }}
            </p>
            <p class="log-card__meta">
              时间：{{ item.created_at || '未知' }}
            </p>
            <p v-if="item.message" class="log-card__message">{{ item.message }}</p>
          </article>
        </div>
      </div>
    </div>
  </PanelCard>
</template>

<style scoped>
.dingtalk-panel {
  display: grid;
  gap: 20px;
}

.scope-card,
.notice-box {
  display: grid;
  gap: 10px;
  padding: 16px 18px;
  border-radius: 18px;
  border: 1px solid rgba(37, 99, 235, 0.14);
  background: rgba(255, 255, 255, 0.72);
}

.scope-card__header,
.scope-card__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.scope-card__header span,
.scope-card__meta,
.notice-box p {
  color: var(--text-secondary);
  line-height: 1.6;
}

.scope-card__select {
  flex: 1;
  min-height: 38px;
  border-radius: 10px;
  border: 1px solid rgba(37, 99, 235, 0.16);
  background: rgba(255, 255, 255, 0.9);
  padding: 0 12px;
}

.binding-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.summary-card {
  display: grid;
  gap: 6px;
  padding: 16px 18px;
  border-radius: 18px;
  border: 1px solid rgba(37, 99, 235, 0.12);
  background: rgba(255, 255, 255, 0.72);
}

.summary-card strong {
  font-size: 16px;
  word-break: break-all;
}

.summary-card p,
.summary-card__label {
  color: var(--text-secondary);
  line-height: 1.6;
}

.summary-card__label {
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.event-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.event-pill {
  display: inline-flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 18px;
  background: rgba(37, 99, 235, 0.08);
  color: var(--text-primary);
}

.event-pill span {
  display: grid;
  gap: 4px;
}

.event-pill small,
.template-card__header p,
.logs-section__header p,
.logs-empty,
.log-card__meta,
.log-card__message {
  color: var(--text-secondary);
}

.template-card {
  display: grid;
  gap: 12px;
  padding: 18px;
  border-radius: 20px;
  border: 1px solid rgba(37, 99, 235, 0.14);
  background: rgba(255, 255, 255, 0.68);
}

.template-card__header {
  display: grid;
  gap: 6px;
}

.integration-switch {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}

.logs-section {
  display: grid;
  gap: 14px;
  padding-top: 8px;
  border-top: 1px solid rgba(37, 99, 235, 0.1);
}

.logs-section__header,
.log-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.logs-empty {
  padding: 18px;
  border-radius: 18px;
  background: rgba(15, 23, 42, 0.04);
}

.logs-list {
  display: grid;
  gap: 12px;
}

.log-card {
  display: grid;
  gap: 8px;
  padding: 16px 18px;
  border-radius: 18px;
  border: 1px solid rgba(37, 99, 235, 0.12);
  background: rgba(255, 255, 255, 0.72);
}

.log-card__meta,
.log-card__message {
  line-height: 1.6;
}

.log-status {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.log-status.success {
  background: rgba(34, 197, 94, 0.12);
  color: #166534;
}

.log-status.failed {
  background: rgba(239, 68, 68, 0.12);
  color: #991b1b;
}

@media (max-width: 900px) {
  .binding-summary {
    grid-template-columns: 1fr;
  }

  .scope-card__header,
  .scope-card__row,
  .logs-section__header,
  .log-card__top {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
