<template>
  <div class="workspace-page">
    <PageHero
      eyebrow="Admin Workspace"
      title="Agent Studio"
      description="在这里管理模板、创建课程 Agent，并直接触发部署与状态检查。"
    />

    <div class="workspace-split studio-layout">
      <PanelCard title="模板库" subtitle="先选一个模板作为课程 Agent 的起点。">
        <div v-if="templateList.length" class="resource-list">
          <button
            v-for="item in templateList"
            :key="item.id"
            type="button"
            class="studio-item"
            :class="{ active: selectedTemplate?.id === item.id }"
            @click="selectedTemplate = item"
          >
            <strong>{{ item.name }}</strong>
            <p>{{ item.type }} · 模型 {{ item.model }}</p>
          </button>
        </div>
        <InfoState v-else title="暂无模板" description="创建第一个模板后，课程 Agent 可以从这里快速生成。" />
      </PanelCard>

      <div class="workspace-stack">
        <PanelCard title="Agent 列表" subtitle="当前已保存的课程 Agent。">
          <div v-if="agentList.length" class="resource-list">
            <button
              v-for="item in agentList"
              :key="item.id"
              type="button"
              class="studio-item"
              :class="{ active: selectedAgent?.id === item.id }"
              @click="selectedAgent = item"
            >
              <strong>{{ item.name }}</strong>
              <p>{{ item.type }} · {{ item.tools }} 个工具 · {{ item.updatedAt }}</p>
            </button>
          </div>
          <InfoState v-else title="暂无 Agent" description="先在右侧创建一个课程 Agent，然后回到这里查看和部署。" />
        </PanelCard>

        <PanelCard title="快速创建" subtitle="从模板或空白配置开始创建 Agent。">
          <div class="form-grid columns-2">
            <div class="field-block">
              <label>Agent 名称</label>
              <input v-model="agentForm.name" type="text" placeholder="例如：算法诊断 Agent" />
            </div>
            <div class="field-block">
              <label>Agent 类型</label>
              <select v-model="agentForm.agent_type">
                <option value="tutor">tutor</option>
                <option value="grader">grader</option>
                <option value="planner">planner</option>
                <option value="explorer">explorer</option>
              </select>
            </div>
          </div>
          <div class="field-block">
            <label>系统提示词</label>
            <textarea v-model="agentForm.prompt" rows="5" placeholder="描述这个 Agent 的职责、边界和风格" />
          </div>
          <div class="hero-actions">
            <button type="button" class="btn-primary" @click="createAgent">保存 Agent</button>
            <button type="button" class="btn-secondary" @click="applyTemplate">套用模板</button>
          </div>
        </PanelCard>
      </div>

      <PanelCard title="部署与状态" subtitle="把当前 Agent 拉起到可运行状态，并检查运行信息。">
        <div class="timeline-list">
          <div class="timeline-item">
            <h4>当前选中</h4>
            <p>{{ selectedAgent?.name || '尚未选择 Agent' }}</p>
          </div>
          <div class="timeline-item">
            <h4>部署状态</h4>
            <p>{{ deployStatus.status || '未部署' }}</p>
          </div>
          <div class="timeline-item">
            <h4>运行副本</h4>
            <p>{{ deployStatus.replicas ?? 0 }}</p>
          </div>
          <div class="timeline-item">
            <h4>Pod / 实例</h4>
            <p>{{ deployStatus.pod || '尚未生成' }}</p>
          </div>
        </div>
        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="!selectedAgent" @click="deploySelectedAgent">部署 Agent</button>
          <button type="button" class="btn-secondary" :disabled="!selectedAgent" @click="refreshDeployStatus">刷新状态</button>
        </div>
      </PanelCard>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { agentApi, agentDeployApi, agentTemplateApi } from '@/api'
import { summarizeAgents, summarizeAgentTemplates } from '@/utils/adminWorkspaces'
import InfoState from '@/components/ui/InfoState.vue'
import PageHero from '@/components/ui/PageHero.vue'
import PanelCard from '@/components/ui/PanelCard.vue'

const templateList = ref([])
const agentList = ref([])
const selectedTemplate = ref(null)
const selectedAgent = ref(null)
const deployStatus = ref({})

const agentForm = ref({
  name: '',
  agent_type: 'tutor',
  prompt: '',
})

async function loadStudio() {
  try {
    const [templateRes, agentRes] = await Promise.all([
      agentTemplateApi.list(),
      agentApi.list(),
    ])
    templateList.value = summarizeAgentTemplates(templateRes?.data)
    agentList.value = summarizeAgents(agentRes?.data)
    selectedTemplate.value = templateList.value[0] || null
    selectedAgent.value = selectedAgent.value
      ? agentList.value.find((item) => item.id === selectedAgent.value.id) || agentList.value[0] || null
      : agentList.value[0] || null
  } catch {
    templateList.value = []
    agentList.value = []
  }
}

function applyTemplate() {
  if (!selectedTemplate.value) {
    ElMessage.warning('请先选择一个模板')
    return
  }
  agentForm.value.name = `${selectedTemplate.value.name}-实例`
  agentForm.value.agent_type = selectedTemplate.value.type === 'grading' ? 'grader' : 'tutor'
  agentForm.value.prompt = `你是${selectedTemplate.value.name}，请围绕课程场景提供稳定、清晰、可追踪的支持。`
}

async function createAgent() {
  if (!agentForm.value.name.trim()) {
    ElMessage.warning('请填写 Agent 名称')
    return
  }
  try {
    await agentApi.create({
      name: agentForm.value.name,
      prompt: agentForm.value.prompt,
      agent_type: agentForm.value.agent_type,
      enabled_tools: [],
      memory_enabled: true,
      callable_by_others: true,
    })
    ElMessage.success('Agent 已保存')
    await loadStudio()
  } catch {
    ElMessage.error('Agent 保存失败')
  }
}

async function deploySelectedAgent() {
  if (!selectedAgent.value) return
  try {
    const res = await agentDeployApi.deploy({
      agent_id: selectedAgent.value.id,
      config: { mode: selectedAgent.value.type },
    })
    deployStatus.value = res?.data || {}
    ElMessage.success('部署任务已启动')
  } catch {
    ElMessage.error('部署失败')
  }
}

async function refreshDeployStatus() {
  if (!selectedAgent.value) return
  try {
    const res = await agentDeployApi.status(selectedAgent.value.id)
    deployStatus.value = res?.data || {}
  } catch {
    ElMessage.error('状态获取失败')
  }
}

onMounted(loadStudio)
</script>

<style scoped>
.studio-layout {
  grid-template-columns: 320px minmax(0, 1fr) 320px;
}

.studio-item {
  width: 100%;
  text-align: left;
  padding: 12px 14px;
  border-radius: 16px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: rgba(255,255,255,0.55);
}

.studio-item.active {
  border-color: rgba(37, 99, 235, 0.25);
  background: rgba(37, 99, 235, 0.06);
}

.studio-item strong {
  display: block;
  margin-bottom: 6px;
  color: var(--text-primary);
}

.studio-item p {
  color: var(--text-secondary);
  line-height: 1.5;
}

@media (max-width: 1280px) {
  .studio-layout {
    grid-template-columns: 1fr;
  }
}
</style>
