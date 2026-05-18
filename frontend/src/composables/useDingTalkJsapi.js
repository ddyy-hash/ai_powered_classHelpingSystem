/**
 * 钉钉 H5 微应用接入组合式函数。
 *
 * 主要职责：
 * 1. 判断当前页面是否运行在钉钉客户端容器内。
 * 2. 按需动态加载钉钉 JSAPI SDK。
 * 3. 初始化 `dd.config`，为后续 JSAPI 调用申请权限。
 * 4. 封装设置标题、关闭窗口、获取免登授权码、扫码等常用能力。
 *
 * 使用方式：
 * ```js
 * import { useDingTalkJsapi } from '@/composables/useDingTalkJsapi'
 *
 * const { isDingTalk, ready, getAuthCode } = useDingTalkJsapi()
 *
 * onMounted(async () => {
 *   if (isDingTalk.value) {
 *     await ready
 *     const code = await getAuthCode()
 *     // 将授权码交给后端换取平台令牌
 *   }
 * })
 * ```
 *
 * 说明：
 * - `dd.config` 依赖后端签名票据，本函数会自动请求对应接口。
 * - 当页面不在钉钉容器内运行时，相关方法会直接返回 `{ skipped: true }`。
 * - SDK 脚本只会加载一次，并在多个组件实例之间复用。
 */

import { computed, readonly, ref } from 'vue'
import api from '@/api'

// 在所有组合式函数实例之间共享的单例状态

/** 标记钉钉 SDK 脚本是否已经注入页面 */
const _sdkLoaded = ref(false)
/** 在 dd.ready() 触发后完成解析 */
let _readyPromise = null
let _readyResolve = null
let _readyReject = null

_resetReadyPromise()

function _resetReadyPromise() {
  _readyPromise = new Promise((resolve, reject) => {
    _readyResolve = resolve
    _readyReject = reject
  })
}

// 钉钉容器检测

/**
 * 判断当前页面是否运行在钉钉客户端中。
 *
 * 检测顺序按可靠性从高到低：
 * 1. `window.__dtjs_version`
 * 2. `window.DingTalkPC`
 * 3. User-Agent 中包含 `DingTalk`
 */
function _detectDingTalk() {
  if (typeof window === 'undefined') return false
  if (window.__dtjs_version) return true
  if (window.DingTalkPC) return true
  const ua = navigator.userAgent || ''
  return /DingTalk/i.test(ua)
}

const _isDingTalk = ref(_detectDingTalk())

// SDK 加载

const JSAPI_SDK_URL = 'https://g.alicdn.com/dingding/dingtalk-jsapi/2.10.3/dingtalk.open.js'

function _loadSdk() {
  if (_sdkLoaded.value) return Promise.resolve()
  if (typeof window === 'undefined') return Promise.resolve()

  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${JSAPI_SDK_URL}"]`)) {
      _sdkLoaded.value = true
      resolve()
      return
    }
    const script = document.createElement('script')
    script.src = JSAPI_SDK_URL
    script.async = true
    script.onload = () => { _sdkLoaded.value = true; resolve() }
    script.onerror = () => reject(new Error('DingTalk JSAPI SDK load failed'))
    document.head.appendChild(script)
  })
}

// dd.config 初始化

/**
 * 从后端获取签名票据后调用 dd.config()。
 * 每次页面生命周期只需要初始化一次，重复调用会复用同一份 Promise。
 */
async function _initConfig() {
  if (!_isDingTalk.value) {
    // 不在钉钉容器内时立即返回，避免调用方阻塞
    _readyResolve({ skipped: true, reason: 'not_dingtalk' })
    return
  }

  try {
    await _loadSdk()

    // 从后端获取 JSAPI 票据
    const res = await api.get('/adapt/gateway/dingtalk/jsapi/ticket', {
      params: { url: window.location.href }
    })
    const ticket = res?.data || {}

    const dd = window.dd
    if (!dd?.config) {
      throw new Error('dd.config not available after SDK load')
    }

    dd.config({
      agentId:   ticket.agentId   || '',
      corpId:    ticket.corpId    || '',
      timeStamp: ticket.timeStamp || 0,
      nonceStr:  ticket.nonceStr  || '',
      signature: ticket.signature || '',
      type:      0,  // 0 = 企业内部应用
      jsApiList: [
        'biz.user.get',
        'biz.user.getUserInfo',
        'runtime.info',
        'device.base.getUUID',
        'biz.util.scanCard',
        'biz.util.scan',
        'biz.navigation.setTitle',
        'biz.navigation.close',
        'biz.navigation.goBack',
        'biz.chat.chooseConversation',
        'biz.ding.post',
        'requestAuthCode',
      ],
    })

    dd.error((err) => {
      console.warn('[DingTalk JSAPI] dd.error', err)
      _readyReject(err)
    })

    dd.ready(() => {
      _readyResolve({ ok: true })
    })
  } catch (err) {
    console.error('[DingTalk JSAPI] init failed', err)
    _readyReject(err)
  }
}

// JSAPI 能力封装

function _dd() {
  return window.dd || null
}

function _noop(result = { skipped: true }) {
  return Promise.resolve(result)
}

/**
 * 获取钉钉免登授权码。
 * 该授权码应交由后端完成身份换取。
 */
function getAuthCode(corpId) {
  if (!_isDingTalk.value) return _noop({ skipped: true, code: null })
  return new Promise((resolve, reject) => {
    const dd = _dd()
    if (!dd) return reject(new Error('dd not available'))
    dd.requestAuthCode({
      corpId: corpId || '',
      onSuccess: (res) => resolve({ code: res.code }),
      onFail:    (err) => reject(err),
    })
  })
}

/**
 * 设置钉钉容器内的导航栏标题。
 */
function setTitle(title) {
  if (!_isDingTalk.value) return _noop()
  return new Promise((resolve, reject) => {
    const dd = _dd()
    if (!dd) return reject(new Error('dd not available'))
    dd.biz.navigation.setTitle({
      title,
      onSuccess: resolve,
      onFail:    reject,
    })
  })
}

/**
 * 关闭当前钉钉 H5 微应用窗口。
 */
function closeWindow() {
  if (!_isDingTalk.value) return _noop()
  return new Promise((resolve, reject) => {
    const dd = _dd()
    if (!dd) return reject(new Error('dd not available'))
    dd.biz.navigation.close({
      onSuccess: resolve,
      onFail:    reject,
    })
  })
}

/**
 * 打开钉钉扫码能力。
 * 成功后返回形如 `{ text: '...' }` 的结果。
 */
function scanQRCode() {
  if (!_isDingTalk.value) return _noop({ skipped: true, text: null })
  return new Promise((resolve, reject) => {
    const dd = _dd()
    if (!dd) return reject(new Error('dd not available'))
    dd.biz.util.scan({
      type: 'all',
      onSuccess: (res) => resolve({ text: res.text }),
      onFail:    reject,
    })
  })
}

/**
 * 获取当前用户在钉钉容器中的基础信息。
 * 成功时返回包含用户标识与头像信息的对象。
 */
function getCurrentUserInfo() {
  if (!_isDingTalk.value) return _noop({ skipped: true })
  return new Promise((resolve, reject) => {
    const dd = _dd()
    if (!dd) return reject(new Error('dd not available'))
    // 这里通过 runtime.info 获取容器基础信息，完整用户身份仍需后端授权流程配合。
    dd.runtime.info({
      onSuccess: (res) => resolve(res),
      onFail:    reject,
    })
  })
}

// 组合式函数导出

let _initStarted = false

export function useDingTalkJsapi() {
  // 首次使用时触发配置初始化。
  if (!_initStarted) {
    _initStarted = true
    // 不阻塞当前调用链，保持组合式函数本身同步返回。
    _initConfig().catch(() => {})
  }

  return {
    /** 是否运行在钉钉客户端中。 */
    isDingTalk: readonly(_isDingTalk),
    /** 是否已经完成钉钉 SDK 脚本加载。 */
    sdkLoaded:  readonly(_sdkLoaded),
    /**
     * 在 dd.ready() 触发后完成解析。
     * 调用任何 JSAPI 方法前都应先等待该 Promise。
     */
    get ready() { return _readyPromise },

    // JSAPI 方法封装
    getAuthCode,
    setTitle,
    closeWindow,
    scanQRCode,
    getCurrentUserInfo,
  }
}

