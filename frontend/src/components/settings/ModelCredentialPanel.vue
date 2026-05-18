<template>
  <div class="credential-panel">
    <div v-if="isAdmin" class="credential-panel__scope">
      <div class="credential-panel__header">
        <h3>代管用户</h3>
        <p>管理员只能看到掩码，必要时可覆盖重填目标用户的模型凭证。</p>
      </div>
      <div class="credential-panel__scope-row">
        <select v-model="selectedUserId" class="credential-panel__select">
          <option
            v-for="user in userOptions"
            :key="user.id"
            :value="user.id"
          >
            {{ user.username }} · {{ user.role }}
          </option>
        </select>
        <span class="credential-panel__scope-meta">
          {{ selectedUser?.email || '未选择用户' }}
        </span>
      </div>
    </div>

    <div class="credential-panel__header">
      <h3>模型与 API Key</h3>
      <p>用户绑定优先于系统默认 `.env`。未填写时保留现有密钥，只更新 Base URL 或默认模型。</p>
    </div>

    <div v-if="loading" class="credential-panel__empty">正在加载模型凭证...</div>
    <div v-else class="credential-grid">
      <article
        v-for="card in cards"
        :key="card.provider"
        class="credential-card"
      >
        <div class="credential-card__top">
          <div>
            <h4>{{ card.label }}</h4>
            <p>{{ card.source === 'user' ? '用户绑定' : card.source === 'system' ? '系统默认' : '未绑定' }}</p>
          </div>
          <span class="credential-card__badge" :class="`source-${card.source}`">
            {{ card.maskedKey }}
          </span>
        </div>

        <div class="credential-card__fields">
          <label class="credential-field">
            <span>API Key</span>
            <input
              v-model="forms[card.provider].apiKey"
              type="password"
              placeholder="已绑定可留空，覆盖时重新输入"
            />
          </label>

          <label class="credential-field">
            <span>Base URL</span>
            <input
              v-model="forms[card.provider].baseUrl"
              type="text"
              placeholder="使用提供商默认地址"
            />
          </label>

          <label class="credential-field">
            <span>默认模型</span>
            <input
              v-model="forms[card.provider].defaultModel"
              type="text"
              placeholder="例如 kimi-k2.5 / gpt-4o-mini"
            />
          </label>

          <label class="credential-field credential-field--toggle">
            <span>启用该绑定</span>
            <input v-model="forms[card.provider].isActive" type="checkbox" />
          </label>
        </div>

        <div class="credential-card__meta">
          <span>{{ card.updatedAt ? `最近更新：${card.updatedAt}` : '尚未保存' }}</span>
          <span v-if="card.updatedBy">操作者：{{ card.updatedBy }}</span>
        </div>

        <div class="credential-card__actions">
          <button
            class="macos-btn primary"
            :disabled="savingProvider === card.provider || deletingProvider === card.provider"
            @click="saveProvider(card.provider)"
          >
            {{ savingProvider === card.provider ? '保存中...' : '保存 / 覆盖' }}
          </button>
          <button
            class="macos-btn secondary"
            :disabled="deletingProvider === card.provider || !card.hasKey"
            @click="deleteProvider(card.provider)"
          >
            {{ deletingProvider === card.provider ? '删除中...' : '删除绑定' }}
          </button>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { computed, toRef } from 'vue'

import { useModelCredentials } from '@/composables/useModelCredentials'

const props = defineProps({
  currentUser: {
    type: Object,
    default: null,
  },
  isAdmin: {
    type: Boolean,
    default: false,
  },
})

const currentUserRef = computed(() => props.currentUser)
const isAdminRef = toRef(props, 'isAdmin')

const {
  cards,
  forms,
  loading,
  savingProvider,
  deletingProvider,
  userOptions,
  selectedUser,
  selectedUserId,
  saveProvider,
  deleteProvider,
} = useModelCredentials(currentUserRef, isAdminRef)
</script>

<style scoped>
.credential-panel {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.credential-panel__header h3 {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--macos-text);
}

.credential-panel__header p {
  margin: 0;
  font-size: 12px;
  color: var(--macos-text-secondary);
  line-height: 1.5;
}

.credential-panel__scope {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.55);
}

.credential-panel__scope-row {
  display: flex;
  gap: 12px;
  align-items: center;
}

.credential-panel__select {
  flex: 1;
  height: 36px;
  border-radius: 8px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: rgba(255, 255, 255, 0.9);
  padding: 0 12px;
}

.credential-panel__scope-meta {
  font-size: 12px;
  color: var(--macos-text-secondary);
}

.credential-panel__empty {
  padding: 18px;
  border-radius: 12px;
  background: rgba(0, 0, 0, 0.03);
  color: var(--macos-text-secondary);
  font-size: 13px;
}

.credential-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.credential-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px;
  border-radius: 14px;
  border: 1px solid rgba(0, 0, 0, 0.08);
  background: rgba(255, 255, 255, 0.78);
}

.credential-card__top {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.credential-card__top h4 {
  margin: 0 0 4px;
  font-size: 16px;
}

.credential-card__top p {
  margin: 0;
  font-size: 12px;
  color: var(--macos-text-secondary);
}

.credential-card__badge {
  padding: 6px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background: rgba(0, 0, 0, 0.05);
  color: var(--macos-text-secondary);
}

.source-user {
  background: rgba(0, 122, 255, 0.12);
  color: #007aff;
}

.source-system {
  background: rgba(255, 149, 0, 0.12);
  color: #ff9500;
}

.credential-card__fields {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}

.credential-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.credential-field span {
  font-size: 12px;
  color: var(--macos-text-secondary);
}

.credential-field input[type="text"],
.credential-field input[type="password"] {
  height: 36px;
  border-radius: 8px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: rgba(255, 255, 255, 0.92);
  padding: 0 12px;
}

.credential-field--toggle {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.credential-card__meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--macos-text-secondary);
}

.credential-card__actions {
  display: flex;
  gap: 10px;
}

@media (max-width: 960px) {
  .credential-grid {
    grid-template-columns: 1fr;
  }

  .credential-panel__scope-row {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
