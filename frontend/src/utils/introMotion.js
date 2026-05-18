export function clamp01(value) {
  return Math.max(0, Math.min(1, value))
}

export function mix(a, b, t) {
  return a + (b - a) * clamp01(t)
}

export function smoothstep(a, b, value) {
  if (a === b) return value >= b ? 1 : 0
  const t = clamp01((value - a) / (b - a))
  return t * t * (3 - 2 * t)
}

export function resolveCardMorphState({
  frontness = 0,
  detailReadiness = 0,
  relativeFloat = 0,
  visibleMask = 1,
} = {}) {
  const focusMix = clamp01(frontness * 0.72 + detailReadiness * 0.58)
  const entityMix = smoothstep(0.12, 0.92, focusMix) * (0.32 + clamp01(visibleMask) * 0.68)
  const proximity = 1 - smoothstep(0.04, 1.5, Math.abs(relativeFloat))
  const spiralEase = smoothstep(0.08, 0.92, entityMix)
  const riseOffset = -(0.06 + proximity * 0.12 + spiralEase * 0.42)
  const spiralDrift = Math.sign(relativeFloat || 1) * (1 - spiralEase) * 0.28
  const glassOpacity = clamp01(0.04 + entityMix * 0.24)
  const paperOpacity = clamp01(0.14 + entityMix * 0.86)
  const edgeBloom = clamp01(0.12 + entityMix * 0.54)
  const thickness = 0.028 + entityMix * 0.11
  const scaleBoost = 0.74 + entityMix * 0.44 + proximity * 0.08

  return {
    entityMix,
    riseOffset,
    spiralDrift,
    glassOpacity,
    paperOpacity,
    edgeBloom,
    thickness,
    scaleBoost,
  }
}

export function resolveStoryPhaseState(progress = 0) {
  const clamped = clamp01(progress)
  const narrativeStart = smoothstep(0.08, 0.26, clamped)
  const finaleStart = smoothstep(0.84, 0.98, clamped)

  let phase = 'opening'
  if (clamped >= 0.9) phase = 'finale'
  else if (clamped >= 0.12) phase = 'narrative'

  return {
    phase,
    openingFade: 1 - narrativeStart,
    timelineGlow: clamp01(0.16 + narrativeStart * 0.72),
    spiralLift: clamp01(narrativeStart * (1 - finaleStart * 0.35)),
    finaleLift: clamp01(finaleStart),
  }
}

export function resolvePaperCardPresentation({
  isInteractive = false,
  detailReadiness = 0,
  frontness = 0,
} = {}) {
  const presence = clamp01(frontness * 0.58 + detailReadiness * 0.72)
  const detailThreshold = isInteractive && detailReadiness > 0.56 && frontness > 0.72

  return {
    mode: detailThreshold ? 'detail' : 'summary',
    scaleBoost: detailThreshold ? 1.08 + presence * 0.06 : 0.94 + presence * 0.04,
    textOpacity: detailThreshold ? 0.92 : 0.72,
  }
}
