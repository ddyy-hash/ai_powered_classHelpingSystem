import { execSync } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

const sessionName = `intro-wheel-${Date.now()}`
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

  const before = evalJson("() => ({ stageScrollTop: document.querySelector('.stage')?.scrollTop ?? 0, phaseActive: document.querySelector('.narrative')?.classList.contains('narrative--active') ?? false })")

  evalJson("() => { const event = new WheelEvent('wheel', { deltaY: 1200, bubbles: true, cancelable: true }); window.dispatchEvent(event); return { dispatched: true, defaultPrevented: event.defaultPrevented }; }")
  await delay(500)

  const after = evalJson("() => ({ stageScrollTop: document.querySelector('.stage')?.scrollTop ?? 0, phaseActive: document.querySelector('.narrative')?.classList.contains('narrative--active') ?? false })")

  if (!before.phaseActive || !after.phaseActive) {
    throw new Error(`narrative phase did not activate correctly:\n${JSON.stringify({ before, after }, null, 2)}`)
  }

  if ((after.stageScrollTop ?? 0) <= (before.stageScrollTop ?? 0)) {
    throw new Error(`wheel input did not advance the stage scroll position:\n${JSON.stringify({ before, after }, null, 2)}`)
  }

  console.log('intro wheel input ok')
} finally {
  try {
    runPlaywright(['close'])
  } catch {
    // 忽略清理阶段失败，保留原始测试结论。
  }
}
