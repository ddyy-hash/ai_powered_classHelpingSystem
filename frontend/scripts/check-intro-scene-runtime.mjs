import { execSync } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

const sessionName = `intro-runtime-${Date.now()}`
const cliBaseCommand = `npx --yes --package @playwright/cli@latest playwright-cli -s=${sessionName}`
const targetUrl = process.argv[2] || 'http://127.0.0.1:3001'

function runPlaywright(commandArgs) {
  const command = `${cliBaseCommand} ${commandArgs.map((part) => `"${part}"`).join(' ')}`
  return execSync(command, {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    shell: true,
  })
}

try {
  runPlaywright(['open', targetUrl])
  await delay(3000)

  const consoleOutput = [
    runPlaywright(['console', 'warning']),
    runPlaywright(['console', 'error']),
  ].join('\n')
  if (
    /Unhandled error during execution of mounted hook|Cannot assign to read only property 'position'|Property "m" was accessed during render|Cannot read properties of undefined \(reading 'visible'\)/.test(
      consoleOutput
    )
  ) {
    throw new Error(`intro scene reported runtime errors:\n${consoleOutput}`)
  }

  console.log('intro scene runtime ok')
} finally {
  try {
    runPlaywright(['close'])
  } catch {
    // 忽略清理阶段失败，保留原始测试结论。
  }
}
