import { execSync } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

const sessionName = `intro-composition-${Date.now()}`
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

try {
  runPlaywright(['open', targetUrl])
  await delay(2000)
  runPlaywright(['snapshot'])
  runPlaywright(['click', '.opening__invite'])
  await delay(2500)

  evalJson("() => { const stage = document.querySelector('.stage'); if (stage) stage.scrollTop = 2400; return { stageScrollTop: stage?.scrollTop ?? null }; }")
  await delay(1600)

  const composition = evalJson(
    "() => (window.__introSceneDebug?.cards ?? []).map((item) => ({ text: item.title, rootOpacity: Number(item.opacity || 0), centerX: Number(item.screenX || 0), centerY: Number(item.screenY || 0), worldZ: Number(item.worldZ || 0), frontness: Number(item.frontness || 0) }))"
  )

  const visible = composition.filter((item) => item.rootOpacity > 0.12)
  const dominant = visible
    .filter((item) => item.rootOpacity > 0.55)
    .sort((a, b) => b.frontness - a.frontness)[0]

  if (!dominant) {
    throw new Error(`no dominant archive panel found:\n${JSON.stringify(composition, null, 2)}`)
  }

  if (visible.length < 2 || visible.length > 3) {
    throw new Error(`expected at most 3 visible paper cards:\n${JSON.stringify(visible, null, 2)}`)
  }

  if (dominant.centerX < 180 || dominant.centerX > 520) {
    throw new Error(`dominant panel is not in the left-middle foreground zone:\n${JSON.stringify(dominant, null, 2)}`)
  }

  const rightRear = visible.find((item) => item.centerX > dominant.centerX + 180 && item.worldZ < 1)
  if (!rightRear) {
    throw new Error(`expected a smaller right-rear panel behind the statue zone:\n${JSON.stringify(visible, null, 2)}`)
  }

  const leftWing = visible.find((item) => item.centerX < dominant.centerX - 110 && item.worldZ > 1)
  if (!leftWing) {
    throw new Error(`expected a left-front wing panel to keep the half-orbit readable:\n${JSON.stringify(visible, null, 2)}`)
  }

  console.log('intro comet composition ok')
} finally {
  try {
    runPlaywright(['close'])
  } catch {
    // 忽略清理阶段失败，保留原始测试结论。
  }
}
