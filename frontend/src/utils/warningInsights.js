export function summarizeWarningTrends(warnings = [], stats = {}, trendPayload = {}) {
  const list = Array.isArray(warnings) ? warnings : []
  const high =
    trendPayload.high ??
    stats.high ??
    stats.by_level?.high ??
    list.filter((item) => item.level === 'high').length
  const medium =
    trendPayload.medium ??
    stats.medium ??
    stats.by_level?.medium ??
    list.filter((item) => item.level === 'medium').length
  const low =
    trendPayload.low ??
    stats.low ??
    stats.by_level?.low ??
    list.filter((item) => item.level === 'low').length

  const topTrigger = trendPayload.top_trigger || list[0]?.trigger || '近期学习风险'

  if (Array.isArray(trendPayload.trend_cards) && trendPayload.trend_cards.length) {
    return trendPayload.trend_cards
  }

  return [
    {
      title: '高风险优先级',
      description: high > 0 ? `当前有 ${high} 名高风险学生，需要优先进入画像详情查看风险来源。` : '当前没有高风险学生，可优先处理中风险与知识资产更新。',
    },
    {
      title: '中低风险分布',
      description: `中风险 ${medium} 名，低风险 ${low} 名，可结合课程维度安排分层干预。`,
    },
    {
      title: '当前主要触发因子',
      description: `近期最值得关注的触发因子是“${topTrigger}”。`,
    },
  ]
}
