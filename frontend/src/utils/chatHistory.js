export function buildClientChatSessionId(mode = 'general') {
  return `chat_${mode}_${Date.now()}`
}

export function mapServerMessagesToConversation(session) {
  const messages = [...(session?.messages || [])]
    .sort((a, b) => new Date(a.created_at || 0).getTime() - new Date(b.created_at || 0).getTime())
    .map((message) => ({
      role: message.role === 'assistant' ? 'ai' : message.role,
      content: message.content || '',
      time: message.created_at ? new Date(message.created_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) : '',
      thinkingExpanded: false,
      sources: message.sources || [],
    }))

  const firstUserMessage = messages.find((message) => message.role === 'user')
  const title = (firstUserMessage?.content || '未命名会话').slice(0, 18)
  const updatedAt = session?.updated_at || session?.created_at || ''

  return {
    id: session?.session_id,
    sessionId: session?.session_id,
    title,
    time: updatedAt ? new Date(updatedAt).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' }) : '',
    messages,
    sources: [],
    serverBacked: true,
  }
}

export function mergeDismissedSessions(sessions, dismissedIds) {
  return (sessions || []).filter((item) => !dismissedIds.has(item.session_id))
}
