<script setup>
import PanelCard from '@/components/ui/PanelCard.vue'

const props = defineProps({
  form: {
    type: Object,
    required: true,
  },
  status: {
    type: Object,
    default: () => ({}),
  },
  identities: {
    type: Array,
    default: () => [],
  },
  callbackLogs: {
    type: Array,
    default: () => [],
  },
  appAuthUrl: {
    type: String,
    default: '',
  },
  loading: {
    type: Boolean,
    default: false,
  },
  saving: {
    type: Boolean,
    default: false,
  },
  syncing: {
    type: Boolean,
    default: false,
  },
  identitiesLoading: {
    type: Boolean,
    default: false,
  },
  callbackLogsLoading: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['save', 'generate-auth-url', 'sync-org'])
</script>

<template>
  <PanelCard
    title="企业应用 V2"
    subtitle="统一管理免登、身份绑定、组织架构同步和事件回调配置。"
    tone="accent"
  >
    <div class="enterprise-panel">
      <div class="summary-grid">
        <article class="summary-card">
          <span>连接状态</span>
          <strong>{{ status.connected ? '已连接' : '未完成配置' }}</strong>
        </article>
        <article class="summary-card">
          <span>身份绑定数</span>
          <strong>{{ status.identity_binding_count || 0 }}</strong>
        </article>
        <article class="summary-card">
          <span>组织同步</span>
          <strong>{{ status.department_count || 0 }} 部门 / {{ status.user_count || 0 }} 用户</strong>
        </article>
      </div>

      <div class="form-grid columns-2">
        <div class="field-block">
          <label>AppKey</label>
          <input v-model="form.app_key" type="text" placeholder="ding-app-key" />
        </div>
        <div class="field-block">
          <label>AppSecret</label>
          <input v-model="form.app_secret" type="password" placeholder="重填时输入新的 AppSecret" />
        </div>
      </div>

      <div class="form-grid columns-2">
        <div class="field-block">
          <label>CorpId</label>
          <input v-model="form.corp_id" type="text" placeholder="ding-corp-id" />
        </div>
        <div class="field-block">
          <label>AgentId</label>
          <input v-model="form.agent_id" type="text" placeholder="123456" />
        </div>
      </div>

      <div class="form-grid columns-2">
        <div class="field-block">
          <label>回调地址</label>
          <input v-model="form.callback_url" type="text" placeholder="https://your-domain/api/v1/adapt/gateway/dingtalk/app/callback/events" />
        </div>
        <div class="field-block">
          <label>启用企业应用</label>
          <label class="integration-switch">
            <input v-model="form.enabled" type="checkbox" />
            <span>启用企业应用 V2</span>
          </label>
        </div>
      </div>

      <div class="form-grid columns-2">
        <div class="field-block">
          <label>事件 Token</label>
          <input v-model="form.event_token" type="password" placeholder="回调验签 token" />
        </div>
        <div class="field-block">
          <label>AES Key</label>
          <input v-model="form.aes_key" type="password" placeholder="43 位 AESKey" />
        </div>
      </div>

      <div class="hero-actions">
        <button type="button" class="btn-primary" :disabled="saving" @click="emit('save')">
          {{ saving ? '保存中…' : '保存企业应用配置' }}
        </button>
        <button type="button" class="btn-secondary" @click="emit('generate-auth-url')">
          生成免登地址
        </button>
        <button type="button" class="btn-secondary" :disabled="syncing" @click="emit('sync-org')">
          {{ syncing ? '同步中…' : '同步组织架构' }}
        </button>
      </div>

      <div v-if="appAuthUrl" class="field-block">
        <label>免登地址预览</label>
        <textarea :value="appAuthUrl" rows="4" readonly />
      </div>

      <div class="identity-section">
        <div class="identity-section__header">
          <strong>已绑定钉钉身份</strong>
          <span>{{ identitiesLoading ? '正在加载…' : `最近 ${identities.length} 条` }}</span>
        </div>
        <div v-if="!identities.length" class="logs-empty">当前还没有钉钉身份绑定记录。</div>
        <div v-else class="identity-list">
          <article v-for="item in identities" :key="item.union_id" class="identity-card">
            <strong>{{ item.profile?.nick || item.profile?.name || item.union_id }}</strong>
            <p>平台用户：{{ item.platform_user_id }}</p>
            <p>UnionId：{{ item.union_id }}</p>
            <p>更新时间：{{ item.updated_at }}</p>
          </article>
        </div>
      </div>

      <div class="identity-section">
        <div class="identity-section__header">
          <strong>企业应用回调日志</strong>
          <span>{{ callbackLogsLoading ? '正在加载…' : `最近 ${callbackLogs.length} 条` }}</span>
        </div>
        <div v-if="!callbackLogs.length" class="logs-empty">当前还没有回调事件日志。</div>
        <div v-else class="identity-list">
          <article v-for="(item, index) in callbackLogs" :key="item.created_at || index" class="identity-card">
            <strong>{{ item.event_type || 'callback-event' }}</strong>
            <p v-if="item.challenge">challenge：{{ item.challenge }}</p>
            <p>创建时间：{{ item.created_at }}</p>
            <p class="identity-card__raw">{{ item.raw || JSON.stringify(item) }}</p>
          </article>
        </div>
      </div>
    </div>
  </PanelCard>
</template>

<style scoped>
.enterprise-panel {
  display: grid;
  gap: 18px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.summary-card,
.identity-card {
  display: grid;
  gap: 6px;
  padding: 16px 18px;
  border-radius: 18px;
  border: 1px solid rgba(37, 99, 235, 0.12);
  background: rgba(255, 255, 255, 0.72);
}

.summary-card span,
.identity-card p {
  color: var(--text-secondary);
}

.identity-card__raw {
  word-break: break-all;
}

.integration-switch {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
}

.identity-section {
  display: grid;
  gap: 12px;
}

.identity-section__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.logs-empty {
  padding: 16px 18px;
  border-radius: 18px;
  background: rgba(15, 23, 42, 0.04);
  color: var(--text-secondary);
}

.identity-list {
  display: grid;
  gap: 12px;
}

@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
