import { execSync } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

const sessionName = `intro-comet-${Date.now()}`
const cliBaseCommand = `npx --yes --package @playwright/cli@latest playwright-cli -s=${sessionName}`
const targetUrl = process.argv[2] || 'http://127.0.0.1:3000'

function runPlaywright(commandArgs) {
  const command = `${cliBaseCommand} ${commandArgs.map((part) => `"${part}"`).join(' ')}`
  return execSync(command, {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    shell: true,
  })
}

function evalJson(expression) {
  const output = runPlaywright(['eval', expression])
  const match = output.match(/### Result\s*([\s\S]*?)### Ran Playwright code/)
  if (!match) {
    throw new Error(`unexpected eval output:\n${output}`)
  }

  return JSON.parse(match[1].trim())
}

const pageStateExpression =
  "() => { const stage = document.querySelector('.stage'); const debug = window.__introSceneDebug ?? { cards: [] }; return { windowScrollY: window.scrollY, stageScrollTop: stage?.scrollTop ?? null, stageScrollHeight: stage?.scrollHeight ?? null, stageClientHeight: stage?.clientHeight ?? null, modelLoaded: !!debug.modelLoaded, orbitCount: debug.cards.length, orbitStates: debug.cards.map((item) => ({ label: item.title, opacity: Number(item.opacity || 0), screenX: item.screenX, screenY: item.screenY, worldZ: item.worldZ })) }; }"

try {
  runPlaywright(['open', targetUrl])
  await delay(2000)
  runPlaywright(['snapshot'])
  runPlaywright(['click', '.opening__invite'])
  await delay(2500)

  const before = evalJson(pageStateExpression)
  const samples = []
  for (const scrollTop of [1200, 2400, 3600]) {
    evalJson(`() => { const stage = document.querySelector('.stage'); if (stage) stage.scrollTop = ${scrollTop}; return { stageScrollTop: stage?.scrollTop ?? null }; }`)
    await delay(1200)
    samples.push(evalJson(pageStateExpression))
  }

  const afterScroll = samples[samples.length - 1]

  const canScroll =
    (afterScroll.windowScrollY ?? 0) > (before.windowScrollY ?? 0) ||
    (afterScroll.stageScrollTop ?? 0) > (before.stageScrollTop ?? 0)

  if (!canScroll) {
    throw new Error(
      `intro scroll did not advance after stage scroll update:\n${JSON.stringify({ before, afterScroll }, null, 2)}`
    )
  }

  const hasVisiblePanel = samples.some((sample) =>
    (sample.orbitStates ?? []).some((item) => item.opacity > 0.12)
  )
  if (!hasVisiblePanel) {
    throw new Error(
      `intro archive panel stayed hidden after scroll progress advanced:\n${JSON.stringify({ before, samples }, null, 2)}`
    )
  }

  const hasOrbitEnvelope = samples.some((sample) => {
    const visible = (sample.orbitStates ?? []).filter((item) => item.opacity > 0.12)
    return visible.length >= 2 && visible.length <= 3
  })
  if (!hasOrbitEnvelope) {
    throw new Error(
      `intro 3d paper orbit never converged to a 3-card envelope during scroll:\n${JSON.stringify({ before, samples }, null, 2)}`
    )
  }

  const hasModel = samples.some((sample) => sample.modelLoaded)
  if (!hasModel) {
    throw new Error(
      `intro scene never reported the 3d model as loaded:\n${JSON.stringify({ before, samples }, null, 2)}`
    )
  }

  console.log('intro archive panel scroll ok')
} finally {
  try {
    runPlaywright(['close'])
  } catch {
    // 忽略清理阶段失败，保留原始测试结论。
  }
}
