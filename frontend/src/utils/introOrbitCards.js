export function buildOrbitNarrativeCards(chapter) {
  if (!chapter?.cards?.length) return []

  return chapter.cards.map((card, index) => ({
    id: `${chapter.id}-${card.id}`,
    chapterId: chapter.id,
    label: String(card.meta || chapter.eyebrow || 'story').toUpperCase(),
    title: card.title,
    detail: card.body,
    evidence: [
      chapter.callout?.text,
      ...(chapter.pills || []),
    ].filter(Boolean).slice(0, 3),
    tags: (chapter.pills || []).slice(0, 3),
    stat: chapter.callout || { num: chapter.monthDisplay, text: chapter.eyebrow },
    format: 'landscape',
    focus: Boolean(card.focus),
    order: index,
  }))
}
