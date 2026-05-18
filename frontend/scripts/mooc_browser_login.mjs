import fs from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'

import { chromium } from 'playwright'

const LOGIN_URL = 'https://www.icourse163.org/member/ursLogin.htm'
const SUCCESS_COOKIES = new Set(['NTESSTUDYSI', 'STUDY_SESS'])
const OUTPUT_DIR = path.resolve(process.cwd(), '../output/playwright')

function envText(name, fallback = '') {
  return String(process.env[name] || fallback).trim()
}

function isLoginUrl(url) {
  return /\/member\/(ursLogin|login)\.htm/i.test(url)
}

async function ensureOutputDir() {
  await fs.mkdir(OUTPUT_DIR, { recursive: true })
}

async function findFrameWithSelectors(page, selectors, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    for (const frame of page.frames()) {
      for (const selector of selectors) {
        try {
          const locator = frame.locator(selector).first()
          if ((await locator.count()) && await locator.isVisible().catch(() => false)) {
            return { frame, selector, locator }
          }
        } catch {}
      }
    }
    await page.waitForTimeout(400)
  }
  return null
}

async function clickPhoneLoginToggle(page) {
  const candidates = [
    'text=/手机号?登录/',
    'text=/手机登录/',
    'text=/短信登录/',
    'text=/手机号码登录/',
  ]
  const match = await findFrameWithSelectors(page, candidates, 5000)
  if (!match) return
  try {
    await match.locator.click({ timeout: 2000 })
    await page.waitForTimeout(800)
  } catch {}
}

async function fillCredentials(page, username, password) {
  await clickPhoneLoginToggle(page)

  const phoneSelectors = [
    'input[placeholder*="手机号"]',
    'input[name="tel"]',
    'input[type="tel"]',
  ]
  const accountSelectors = [
    'input[placeholder*="账号"]',
    'input[placeholder*="邮箱"]',
    'input[name="username"]',
    'input[type="text"]',
  ]
  const passwordSelectors = [
    'input[placeholder*="密码"]',
    'input[name="pwd"]',
    'input[name="passwd"]',
    'input[type="password"]',
  ]

  const account = (await findFrameWithSelectors(page, phoneSelectors, 12000))
    || (await findFrameWithSelectors(page, accountSelectors, 12000))
  if (!account) {
    throw new Error('MOOC browser login could not find the account input')
  }

  const passwordField = await findFrameWithSelectors(page, passwordSelectors, 12000)
  if (!passwordField) {
    throw new Error('MOOC browser login could not find the password input')
  }

  await account.locator.fill(username)
  await passwordField.locator.fill(password)

  return account.frame
}

async function submitLogin(frame) {
  const selectors = [
    'text=/登\\s*录/',
    'button:has-text("登录")',
    '[class*="submitbtn"]',
    'input[type="submit"]',
  ]
  for (const selector of selectors) {
    try {
      const locator = frame.locator(selector).first()
      if (await locator.count()) {
        await locator.click({ timeout: 3000 })
        return
      }
    } catch {}
  }
  throw new Error('MOOC browser login could not find the submit button')
}

async function waitForLoginSuccess(page, context, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    const cookies = await context.cookies()
    if (cookies.some((cookie) => SUCCESS_COOKIES.has(cookie.name))) {
      return cookies
    }
    const url = page.url()
    if (!isLoginUrl(url)) {
      const currentCookies = await context.cookies()
      if (currentCookies.length) return currentCookies
    }
    await page.waitForTimeout(500)
  }
  throw new Error('Timed out waiting for MOOC browser login success')
}

async function extractVisibleError(page) {
  const candidates = [
    '.ux-passport-phone-login_errtip',
    '.ux-ppr-password_errtip',
    '.error',
    'text=/账号或密码错误/',
    'text=/帐号或密码错误/',
  ]
  for (const frame of page.frames()) {
    for (const selector of candidates) {
      try {
        const locator = frame.locator(selector).first()
        if (!(await locator.count())) continue
        const text = (await locator.innerText()).trim()
        if (text) return text
      } catch {}
    }
  }
  return ''
}

async function main() {
  const username = envText('MOOC_USERNAME')
  const password = envText('MOOC_PASSWORD')
  const headless = envText('MOOC_BROWSER_HEADLESS', 'true') !== 'false'
  const timeoutMs = Number(envText('MOOC_BROWSER_TIMEOUT_MS', '120000'))

  if (!username || !password) {
    throw new Error('MOOC browser login requires MOOC_USERNAME and MOOC_PASSWORD')
  }

  await ensureOutputDir()
  const browser = await chromium.launch({
    headless,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  })

  const context = await browser.newContext({
    locale: 'zh-CN',
    viewport: { width: 1440, height: 960 },
  })
  const page = await context.newPage()

  try {
    await page.goto(LOGIN_URL, { waitUntil: 'domcontentloaded', timeout: timeoutMs })
    await page.waitForLoadState('networkidle', { timeout: timeoutMs }).catch(() => {})

    const frame = await fillCredentials(page, username, password)
    await submitLogin(frame)

    const cookies = await waitForLoginSuccess(page, context, timeoutMs)
    await page.goto('https://www.icourse163.org/member/index.htm', { waitUntil: 'domcontentloaded', timeout: timeoutMs }).catch(() => {})

    process.stdout.write(JSON.stringify({
      success: true,
      login_mode: 'browser',
      bound_at: new Date().toISOString(),
      final_url: page.url(),
      cookies,
    }))
  } catch (error) {
    const screenshotPath = path.join(OUTPUT_DIR, 'mooc-browser-login-failure.png')
    await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {})
    const visibleError = await extractVisibleError(page).catch(() => '')
    process.stdout.write(JSON.stringify({
      success: false,
      error: visibleError || String(error?.message || error),
      final_url: page.url(),
      screenshot_path: screenshotPath,
    }))
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}

main().catch(async (error) => {
  process.stdout.write(JSON.stringify({
    success: false,
    error: String(error?.message || error),
  }))
  process.exitCode = 1
})
