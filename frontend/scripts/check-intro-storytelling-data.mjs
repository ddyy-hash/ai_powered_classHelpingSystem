import {
  springOpening,
  springMeteors,
  springFinaleFeatures,
  storyMonths,
  storyChapters,
  buildStoryProgress,
  buildMeteorOrbitLayout,
  buildArchivePanelsLayout,
  buildPaperOrbitSceneLayout,
  resolveOrbitDetailCard,
  resolveOrbitDetailPlacement,
  buildTunnelFrames,
  buildFloatingCards,
} from '../src/utils/introStorytelling.js'
import {
  resolveIntroSceneTarget,
  resolveStatueProgressRotation,
} from '../src/utils/introSceneMath.js'

if (storyMonths.length !== 12) {
  throw new Error(`expected 12 months, got ${storyMonths.length}`)
}

if (storyChapters.length < 4) {
  throw new Error(`expected at least 4 chapters, got ${storyChapters.length}`)
}

if (!Array.isArray(springOpening?.headlineLines) || springOpening.headlineLines.length !== 3) {
  throw new Error('expected 3 opening headline lines')
}

if (!springOpening?.tagline?.includes('AI')) {
  throw new Error('expected opening tagline to mention AI')
}

if (!storyChapters.every((chapter) => Array.isArray(chapter.cards) && chapter.cards.length >= 3)) {
  throw new Error('expected every chapter to provide at least 3 floating cards')
}

const progress = buildStoryProgress(0.34)
if (progress.activeMonth.label !== 'APR') {
  throw new Error(`expected active month APR, got ${progress.activeMonth.label}`)
}

const cards = buildFloatingCards(storyChapters[1], 0.5)
if (cards.length < 3) {
  throw new Error('expected at least 3 floating cards')
}

if (!cards.some((item) => item.isFocus)) {
  throw new Error('expected one focus card')
}

if (!cards.every((item) => Number.isFinite(item.x) && Number.isFinite(item.y) && Number.isFinite(item.scale))) {
  throw new Error('expected floating cards to have numeric layout values')
}

if (!Array.isArray(springMeteors) || springMeteors.length < 10) {
  throw new Error(`expected at least 10 meteors, got ${springMeteors?.length ?? 0}`)
}

if (!springMeteors.every((meteor) => Array.isArray(meteor.tags) && meteor.tags.length >= 3)) {
  throw new Error('expected each meteor to provide 3 or more tags')
}

const orbitItems = buildMeteorOrbitLayout({
  progress: 0.42,
  items: springMeteors,
  centerX: 62,
  centerY: 52,
  radiusX: 28,
  radiusY: 10,
})

if (orbitItems.length !== springMeteors.length) {
  throw new Error('expected orbit layout count to match meteors')
}

if (!orbitItems.every((item) => item.depth >= 0 && item.depth <= 1)) {
  throw new Error('expected orbit layout depth to stay within 0..1')
}

const archivePanels = buildArchivePanelsLayout({
  progress: 0.42,
  items: springMeteors,
})

if (archivePanels.length !== springMeteors.length) {
  throw new Error('expected archive layout count to match meteors')
}

const visibleArchivePanels = archivePanels.filter((item) => item.opacity > 0.12)
if (visibleArchivePanels.length < 4 || visibleArchivePanels.length > 6) {
  throw new Error(
    `expected about 5 visible archive panels, got ${visibleArchivePanels.length}`
  )
}

const visibleXs = visibleArchivePanels.map((item) => item.x)
const archiveSpan = Math.max(...visibleXs) - Math.min(...visibleXs)
if (archiveSpan < 42) {
  throw new Error(
    `expected archive panels to spread into a half-orbit track, got span ${archiveSpan.toFixed(2)}`
  )
}

const frontCard = [...visibleArchivePanels].sort((a, b) => (b.detailOpacity + b.depth) - (a.detailOpacity + a.depth))[0]
if (!frontCard) {
  throw new Error('expected one front focus card')
}

if (!visibleArchivePanels.every((item) => Number.isFinite(item.orbitAngle))) {
  throw new Error(
    `expected visible archive panels to expose orbit angles:\n${JSON.stringify(visibleArchivePanels.map(({ x, depth, orbitAngle }) => ({ x, depth, orbitAngle })), null, 2)}`
  )
}

const orbitAngles = visibleArchivePanels.map((item) => item.orbitAngle)
if (Math.min(...orbitAngles) > -1.0 || Math.max(...orbitAngles) < 1.0) {
  throw new Error(
    `expected archive panels to span a real orbit arc:\n${JSON.stringify(orbitAngles, null, 2)}`
  )
}

if (Math.abs(frontCard.orbitAngle) > 0.35) {
  throw new Error(
    `expected focus card to sit near the front of the orbit, got angle ${frontCard.orbitAngle.toFixed(3)}`
  )
}

if (frontCard.x < 26 || frontCard.x > 47) {
  throw new Error(
    `expected front focus card to stay in the left-middle foreground, got x ${frontCard.x.toFixed(2)}`
  )
}

const leftCards = visibleArchivePanels.filter((item) => item.x < frontCard.x)
const rightCards = visibleArchivePanels.filter((item) => item.x > frontCard.x)
if (leftCards.length < 1 || rightCards.length < 2) {
  throw new Error(
    `expected cards on both sides of the focus card:\n${JSON.stringify(visibleArchivePanels.map(({ x, opacity, depth }) => ({ x, opacity, depth })), null, 2)}`
  )
}

const depthValues = visibleArchivePanels.map((item) => item.depth)
const depthSpread = Math.max(...depthValues) - Math.min(...depthValues)
if (depthSpread < 180) {
  throw new Error(
    `expected strong front/mid/back depth separation, got spread ${depthSpread.toFixed(2)}`
  )
}

const hasFrontLayer = visibleArchivePanels.some((item) => item.depth >= 220)
const hasMidLayer = visibleArchivePanels.some((item) => item.depth > 20 && item.depth < 220)
const hasBackLayer = visibleArchivePanels.some((item) => item.depth <= 60)
if (!(hasFrontLayer && hasMidLayer && hasBackLayer)) {
  throw new Error(
    `expected archive panels to cover front/mid/back layers:\n${JSON.stringify(visibleArchivePanels.map(({ x, depth, opacity }) => ({ x, depth, opacity })), null, 2)}`
  )
}

const strongestLeftYaw = Math.max(...leftCards.map((item) => item.cardYaw))
const strongestRightYaw = Math.min(...rightCards.map((item) => item.cardYaw))
if (!(strongestLeftYaw > 10 && strongestRightYaw < -10)) {
  throw new Error(
    `expected left/right cards to lean in opposite directions:\n${JSON.stringify({ strongestLeftYaw, strongestRightYaw }, null, 2)}`
  )
}

const paperOrbitCards = buildPaperOrbitSceneLayout({
  progress: 0.42,
  items: springMeteors,
  viewportWidth: 1440,
  viewportHeight: 900,
})
const visiblePaperOrbitCards = paperOrbitCards.filter((item) => item.visible && item.opacity > 0.12)
if (visiblePaperOrbitCards.length < 4 || visiblePaperOrbitCards.length > 5) {
  throw new Error(
    `expected 4-5 visible exhibit panels around the sculpture, got ${visiblePaperOrbitCards.length}`
  )
}

if (!visiblePaperOrbitCards.every((item) => Number.isFinite(item.position?.x) && Number.isFinite(item.position?.z))) {
  throw new Error(
    `expected 3d paper cards to expose finite world positions:\n${JSON.stringify(visiblePaperOrbitCards, null, 2)}`
  )
}

const frontPaperCard = [...visiblePaperOrbitCards].sort((a, b) => b.position.z - a.position.z)[0]
const rearPaperCard = [...visiblePaperOrbitCards].sort((a, b) => a.position.z - b.position.z)[0]
if (!(frontPaperCard.position.z > 2.5 && rearPaperCard.position.z < 2.4)) {
  throw new Error(
    `expected paper cards to wrap from camera-near to camera-far positions:\n${JSON.stringify({ frontPaperCard, rearPaperCard }, null, 2)}`
  )
}

if (!(Math.abs(frontPaperCard.rotation.y) < 0.35 && Math.abs(rearPaperCard.rotation.y) > 0.8)) {
  throw new Error(
    `expected 3d paper cards to tilt around the orbit rather than stay front-flat:\n${JSON.stringify({ frontPaperCard, rearPaperCard }, null, 2)}`
  )
}

const paperScaleSpread = frontPaperCard.scale - rearPaperCard.scale
if (paperScaleSpread < 0.18) {
  throw new Error(
    `expected orbit panels to grow noticeably from back to front, got scale spread ${paperScaleSpread.toFixed(3)}`
  )
}

const paperVerticalSpan = Math.max(...visiblePaperOrbitCards.map((item) => item.position.y)) - Math.min(...visiblePaperOrbitCards.map((item) => item.position.y))
if (paperVerticalSpan < 0.55) {
  throw new Error(
    `expected orbit panels to travel in a gentle vertical helix, got y span ${paperVerticalSpan.toFixed(3)}`
  )
}

if (!visiblePaperOrbitCards.every((item) =>
  Number.isFinite(item.entityMix) &&
  Number.isFinite(item.thickness) &&
  Number.isFinite(item.glassOpacity) &&
  Number.isFinite(item.detailReadiness)
)) {
  throw new Error(
    `expected orbit panels to expose entity / thickness / glass / detail metrics:\n${JSON.stringify(visiblePaperOrbitCards, null, 2)}`
  )
}

if (!(frontPaperCard.entityMix > 0.85 && rearPaperCard.entityMix < frontPaperCard.entityMix)) {
  throw new Error(
    `expected front orbit panel to feel most solid and rear panel to remain more transparent:\n${JSON.stringify({ frontPaperCard, rearPaperCard }, null, 2)}`
  )
}

const interactiveCards = visiblePaperOrbitCards.filter((item) => item.isInteractive)
if (interactiveCards.length < 1 || interactiveCards.length > 2) {
  throw new Error(
    `expected only the front exhibit panel(s) to be interactive, got ${interactiveCards.length}`
  )
}

const resolvedDetailCard = resolveOrbitDetailCard(visiblePaperOrbitCards, interactiveCards[0]?.id)
if (!resolvedDetailCard || resolvedDetailCard.id !== interactiveCards[0]?.id) {
  throw new Error(
    `expected selected interactive exhibit panel to resolve as detail card:\n${JSON.stringify({ interactiveCards, resolvedDetailCard }, null, 2)}`
  )
}

const fallbackDetailCard = resolveOrbitDetailCard(visiblePaperOrbitCards, 'missing-card')
if (!fallbackDetailCard || !fallbackDetailCard.isInteractive) {
  throw new Error(
    `expected missing selection to fall back to the front interactive exhibit panel:\n${JSON.stringify({ interactiveCards, fallbackDetailCard }, null, 2)}`
  )
}

const detailPlacement = resolveOrbitDetailPlacement(frontPaperCard)
if (!['left', 'right'].includes(detailPlacement)) {
  throw new Error(`expected orbit detail placement to resolve to left/right, got ${detailPlacement}`)
}

const tunnelFrames = buildTunnelFrames(0.27)
if (tunnelFrames.length < 8) {
  throw new Error(`expected at least 8 tunnel frames, got ${tunnelFrames.length}`)
}

if (!tunnelFrames.every((frame) => frame.scale > 0 && frame.opacity >= 0 && frame.opacity <= 1)) {
  throw new Error('expected tunnel frames to have sane scale/opacity values')
}

if (!Array.isArray(springFinaleFeatures) || springFinaleFeatures.length < 8) {
  throw new Error(`expected at least 8 finale features, got ${springFinaleFeatures?.length ?? 0}`)
}

const arrivalScene = resolveIntroSceneTarget({
  sceneFocus: 'arrival',
  progress: 0,
  pointerX: 0,
  pointerY: 0,
})

const fullyScrolledScene = resolveIntroSceneTarget({
  sceneFocus: 'arrival',
  progress: 1,
  pointerX: 0,
  pointerY: 0,
})

if (Math.abs(fullyScrolledScene.camZ - arrivalScene.camZ * 0.9) > 0.001) {
  throw new Error(
    `expected scene camera to zoom in by 10%, got ${fullyScrolledScene.camZ} from ${arrivalScene.camZ}`
  )
}

if (!(fullyScrolledScene.camY < arrivalScene.camY && fullyScrolledScene.lookY > arrivalScene.lookY)) {
  throw new Error(
    `expected scene framing to tilt upward as progress increases:\n${JSON.stringify({ arrivalScene, fullyScrolledScene }, null, 2)}`
  )
}

const startRotation = resolveStatueProgressRotation({ progress: 0, baseRotation: 0.18 })
const endRotation = resolveStatueProgressRotation({ progress: 1, baseRotation: 0.18 })
if (Math.abs((endRotation - startRotation) - Math.PI * 2) > 0.0001) {
  throw new Error(
    `expected statue rotation to complete exactly one full turn:\n${JSON.stringify({ startRotation, endRotation }, null, 2)}`
  )
}

console.log('intro storytelling data ok')
