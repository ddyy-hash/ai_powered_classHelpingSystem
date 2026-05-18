import { summarizeAgents, summarizeAgentTemplates, summarizePlatforms } from '../src/utils/adminWorkspaces.js'

const templates = summarizeAgentTemplates({
  templates: [{ id: '1', name: '答疑Agent', type: 'chat', config: { llm: 'kimi' } }]
})
if (templates[0].name !== '答疑Agent') throw new Error('template summary mismatch')

const agents = summarizeAgents({
  agents: [{ id: 'a1', name: '批改Agent', agent_type: 'grading', enabled_tools: ['read', 'edit'] }]
})
if (agents[0].tools !== 2) throw new Error('agent summary mismatch')

const platforms = summarizePlatforms({
  platforms: [{ id: 'chaoxing', name: '超星学习通', connected: true, last_sync: 'today' }]
})
if (!platforms[0].connected) throw new Error('platform summary mismatch')

console.log('admin workspaces ok')
