<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({
  mode: {
    type: String,
    default: 'login',
  },
  closeOnSuccess: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:mode'])

const router = useRouter()
const authStore = useAuthStore()

const isLoginMode = computed(() => props.mode === 'login')

const loginForm = reactive({ username: '', password: '', remember: false })
const loginLoading = ref(false)
const loginError = ref('')
const showPwd = ref(false)

const regForm = reactive({ username: '', email: '', password: '', role: 'student' })
const regLoading = ref(false)
const regError = ref('')
const regSuccess = ref('')
const showRegPwd = ref(false)

function switchMode(nextMode) {
  emit('update:mode', nextMode)
}

function resetTransientState() {
  loginError.value = ''
  regError.value = ''
  regSuccess.value = ''
  showPwd.value = false
  showRegPwd.value = false
}

async function handleLogin() {
  loginError.value = ''
  loginLoading.value = true
  const result = await authStore.login({
    username: loginForm.username,
    password: loginForm.password,
  })
  loginLoading.value = false

  if (result?.success) {
    if (props.closeOnSuccess) authStore.closeAuthModal()
    router.push('/dashboard')
    return
  }

  loginError.value = result?.message || '用户名或密码不正确。'
}

async function handleRegister() {
  regLoading.value = true
  regError.value = ''
  regSuccess.value = ''
  const result = await authStore.register({
    username: regForm.username,
    email: regForm.email,
    password: regForm.password,
    role: regForm.role,
  })
  regLoading.value = false

  if (result?.code === 200 || result?.success) {
    regSuccess.value = '账号创建成功，正在切换到登录…'
    window.setTimeout(() => {
      regSuccess.value = ''
      switchMode('login')
    }, 1200)
    return
  }

  regError.value = result?.message || '注册失败，请稍后重试。'
}

watch(() => props.mode, resetTransientState)
</script>

<template>
  <div class="auth-form-panel">
    <template v-if="isLoginMode">
      <div class="auth-panel__header">
        <div class="auth-panel__eyebrow">Sign In</div>
        <h2 class="auth-panel__title">欢迎回来</h2>
        <p class="auth-panel__sub">使用平台账号登录工作区</p>
      </div>
      <form class="auth-form" @submit.prevent="handleLogin">
        <div class="form-group">
          <label class="input-label">用户名 / 邮箱</label>
          <div class="input-wrap">
            <svg class="input-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M10 10a4 4 0 100-8 4 4 0 000 8zM2 18a8 8 0 0116 0" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            </svg>
            <input
              v-model="loginForm.username"
              class="input-field input-field--icon"
              type="text"
              placeholder="请输入用户名或邮箱"
              required
              autocomplete="username"
            />
          </div>
        </div>
        <div class="form-group">
          <label class="input-label">密码</label>
          <div class="input-wrap">
            <svg class="input-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <rect x="3" y="9" width="14" height="10" rx="2" stroke="currentColor" stroke-width="1.5"/>
              <path d="M7 9V6a3 3 0 016 0v3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            </svg>
            <input
              v-model="loginForm.password"
              class="input-field input-field--icon"
              :type="showPwd ? 'text' : 'password'"
              placeholder="请输入密码"
              required
              autocomplete="current-password"
            />
            <button
              type="button"
              class="input-action"
              :aria-label="showPwd ? '隐藏密码' : '显示密码'"
              :aria-pressed="showPwd ? 'true' : 'false'"
              @click="showPwd = !showPwd"
            >
              <svg viewBox="0 0 20 20" fill="none" width="16" height="16" aria-hidden="true">
                <path v-if="!showPwd" d="M2 10s3-6 8-6 8 6 8 6-3 6-8 6-8-6-8-6z" stroke="currentColor" stroke-width="1.5"/>
                <circle v-if="!showPwd" cx="10" cy="10" r="2.5" stroke="currentColor" stroke-width="1.5"/>
                <path v-if="showPwd" d="M3 3l14 14M8.5 8.6A2.5 2.5 0 0011.4 11.5M6 5.3C3.8 6.8 2 10 2 10s3 6 8 6c1.5 0 2.9-.4 4.1-1.1M10 4c5 0 8 6 8 6a12.4 12.4 0 01-1.9 2.7" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
              </svg>
            </button>
          </div>
        </div>
        <div class="auth-form__opts">
          <label class="auth-check">
            <input v-model="loginForm.remember" type="checkbox" />
            <span class="auth-check__box"></span>
            <span>记住我</span>
          </label>
        </div>
        <button type="submit" class="btn btn-primary auth-submit" :disabled="loginLoading">
          <svg v-if="loginLoading" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
          </svg>
          {{ loginLoading ? '登录中…' : '登录工作区' }}
        </button>
        <div v-if="loginError" class="auth-error">
          <svg viewBox="0 0 20 20" fill="none" width="16" height="16" aria-hidden="true">
            <circle cx="10" cy="10" r="9" stroke="#ff6098" stroke-width="1.5"/>
            <path d="M10 6v4M10 13v1" stroke="#ff6098" stroke-width="1.5" stroke-linecap="round"/>
          </svg>
          {{ loginError }}
        </div>
        <div class="auth-switch">
          <span>还没有账号？</span>
          <button type="button" class="auth-switch__link" @click="switchMode('register')">立即注册</button>
        </div>
      </form>
    </template>

    <template v-else>
      <div class="auth-panel__header">
        <div class="auth-panel__eyebrow">Sign Up</div>
        <h2 class="auth-panel__title">创建账号</h2>
        <p class="auth-panel__sub">填写信息，立刻开始使用</p>
      </div>
      <form class="auth-form" @submit.prevent="handleRegister">
        <div class="form-group">
          <label class="input-label">用户名</label>
          <div class="input-wrap">
            <svg class="input-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M10 10a4 4 0 100-8 4 4 0 000 8zM2 18a8 8 0 0116 0" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            </svg>
            <input
              v-model="regForm.username"
              class="input-field input-field--icon"
              type="text"
              placeholder="请输入用户名"
              required
              autocomplete="username"
            />
          </div>
        </div>
        <div class="form-group">
          <label class="input-label">邮箱</label>
          <div class="input-wrap">
            <svg class="input-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <rect x="2" y="4" width="16" height="12" rx="2" stroke="currentColor" stroke-width="1.5"/>
              <path d="M2 7l8 5 8-5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            </svg>
            <input
              v-model="regForm.email"
              class="input-field input-field--icon"
              type="email"
              placeholder="请输入邮箱"
              required
              autocomplete="email"
            />
          </div>
        </div>
        <div class="form-group">
          <label class="input-label">密码</label>
          <div class="input-wrap">
            <svg class="input-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <rect x="3" y="9" width="14" height="10" rx="2" stroke="currentColor" stroke-width="1.5"/>
              <path d="M7 9V6a3 3 0 016 0v3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            </svg>
            <input
              v-model="regForm.password"
              class="input-field input-field--icon"
              :type="showRegPwd ? 'text' : 'password'"
              placeholder="请输入密码"
              required
              autocomplete="new-password"
            />
            <button
              type="button"
              class="input-action"
              :aria-label="showRegPwd ? '隐藏密码' : '显示密码'"
              :aria-pressed="showRegPwd ? 'true' : 'false'"
              @click="showRegPwd = !showRegPwd"
            >
              <svg viewBox="0 0 20 20" fill="none" width="16" height="16" aria-hidden="true">
                <path v-if="!showRegPwd" d="M2 10s3-6 8-6 8 6 8 6-3 6-8 6-8-6-8-6z" stroke="currentColor" stroke-width="1.5"/>
                <circle v-if="!showRegPwd" cx="10" cy="10" r="2.5" stroke="currentColor" stroke-width="1.5"/>
                <path v-if="showRegPwd" d="M3 3l14 14M8.5 8.6A2.5 2.5 0 0011.4 11.5M6 5.3C3.8 6.8 2 10 2 10s3 6 8 6c1.5 0 2.9-.4 4.1-1.1M10 4c5 0 8 6 8 6a12.4 12.4 0 01-1.9 2.7" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
              </svg>
            </button>
          </div>
        </div>
        <div class="form-group">
          <label class="input-label">角色</label>
          <div class="input-wrap">
            <svg class="input-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <circle cx="10" cy="7" r="3" stroke="currentColor" stroke-width="1.5"/>
              <path d="M4 17c0-3.3 2.7-6 6-6s6 2.7 6 6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
            </svg>
            <select v-model="regForm.role" class="input-field input-field--icon">
              <option value="student">学生</option>
              <option value="teacher">教师</option>
              <option value="admin">管理员</option>
            </select>
          </div>
        </div>
        <button type="submit" class="btn btn-primary auth-submit" :disabled="regLoading">
          <svg v-if="regLoading" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
          </svg>
          {{ regLoading ? '注册中…' : '创建账号' }}
        </button>
        <div v-if="regError" class="auth-error">
          <svg viewBox="0 0 20 20" fill="none" width="16" height="16" aria-hidden="true">
            <circle cx="10" cy="10" r="9" stroke="#ff6098" stroke-width="1.5"/>
            <path d="M10 6v4M10 13v1" stroke="#ff6098" stroke-width="1.5" stroke-linecap="round"/>
          </svg>
          {{ regError }}
        </div>
        <div v-if="regSuccess" class="auth-success">{{ regSuccess }}</div>
        <div class="auth-switch">
          <span>已有账号？</span>
          <button type="button" class="auth-switch__link" @click="switchMode('login')">去登录</button>
        </div>
      </form>
    </template>
  </div>
</template>

<style scoped>
.auth-form-panel {
  padding: 24px 28px;
}

.auth-panel__header { margin-bottom: 36px; text-align: center; }

.auth-panel__eyebrow {
  font-family: var(--font-display2); font-size: 11px; font-weight: 600; letter-spacing: 0.18em; text-transform: uppercase;
  color: #b4a27a; margin-bottom: 12px; display: inline-flex; align-items: center; gap: 8px;
}
.auth-panel__eyebrow::before, .auth-panel__eyebrow::after { content: ''; display: block; width: 12px; height: 1px; background: #e5e0d8; }

.auth-panel__title {
  font-family: var(--font-display); font-size: 32px; font-weight: 500; color: #1e293b; margin-bottom: 8px; letter-spacing: -0.02em;
}

.auth-panel__sub {
  font-size: 14px; color: #64748b; font-weight: 400; line-height: 1.6;
}

/* ── 表单 ── */
.auth-form { display: flex; flex-direction: column; gap: 24px; margin-top: 32px; }

.form-group { display: flex; flex-direction: column; gap: 8px; }

.input-label {
  font-size: 13px; font-weight: 500; color: #475569; letter-spacing: 0.01em;
}

.input-wrap { position: relative; display: flex; align-items: center; }

.input-icon {
  position: absolute; left: 16px; width: 18px; height: 18px; color: #94a3b8; pointer-events: none; transition: color 0.4s ease;
}

/* Subtle underline/floating style input */
.input-field {
  width: 100%; padding: 14px 16px 14px 44px;
  border: 1px solid transparent; border-bottom: 1px solid #e2e8f0; border-radius: 8px 8px 0 0;
  background: rgba(241, 245, 249, 0.6); font-size: 15px; color: #1e293b; font-weight: 400;
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1); outline: none; font-family: inherit; box-sizing: border-box;
}

.input-field::placeholder { color: #94a3b8; font-weight: 300; transition: opacity 0.3s; }
.input-field:focus::placeholder { opacity: 0; }
.input-field:focus {
  background: #ffffff; border-bottom-color: #0f766e; box-shadow: 0 4px 12px -4px rgba(15, 118, 110, 0.1);
}
.input-field:focus + .input-icon, .input-field:not(:placeholder-shown) + .input-icon { color: #0f766e; }
.input-field--icon { padding-left: 44px; }

select.input-field { appearance: none; color: #1e293b; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23999' stroke-width='2'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: right 10px center; padding-right: 30px !important; }
.input-action { position: absolute; right: 12px; background: none; border: none; cursor: pointer; color: #94a3b8; padding: 4px; transition: color 0.3s ease; }
.input-action:hover { color: #475569; }

.auth-form__opts { display: flex; align-items: center; justify-content: space-between; margin-top: -4px; }
.auth-check { display: flex; align-items: center; gap: 8px; font-size: 13px; color: #64748b; cursor: pointer; transition: color 0.2s; }
.auth-check:hover { color: #334155; }
.auth-check input[type=checkbox] { display: none; }
.auth-check__box {
  width: 16px; height: 16px; border-radius: 4px;
  border: 1px solid #cbd5e1; background: #fff;
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); flex-shrink: 0; display: flex; align-items: center; justify-content: center;
}
.auth-check input:checked + .auth-check__box { background: #0f766e; border-color: #0f766e; }
.auth-check input:checked + .auth-check__box::after {
  content: ''; width: 4px; height: 8px; border: solid white; border-width: 0 2px 2px 0; transform: rotate(45deg); margin-top: -2px;
}

.auth-submit { 
  width: 100%; justify-content: center; padding: 15px 20px; font-size: 15px; letter-spacing: 0.02em; font-weight: 500;
  background: #0f766e; color: #ffffff; border: none; border-radius: 12px; box-shadow: 0 4px 12px rgba(15, 118, 110, 0.2); transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1); margin-top: 8px;
}
.auth-submit:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 6px 16px rgba(15, 118, 110, 0.3); background: #115e59; }
.auth-submit:disabled { opacity: 0.6; cursor: not-allowed; }

.spin { animation: auth-spin 0.8s linear infinite; }
@keyframes auth-spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

.auth-error {
  display: flex; align-items: center; gap: 8px; padding: 12px 16px;
  background: #fef2f2; border: 1px solid #fecaca;
  border-radius: 10px; font-size: 13px; color: #dc2626;
}

.auth-success {
  padding: 12px 16px; border-radius: 10px; font-size: 13px;
  background: #f0fdf4; border: 1px solid #a7f3d0;
  color: #059669; text-align: center;
}

.auth-switch {
  display: flex; align-items: center; justify-content: center; gap: 6px;
  font-size: 14px; color: #64748b; margin-top: 16px; font-weight: 400;
}

.auth-switch__link {
  background: none; border: none; cursor: pointer;
  color: #0f766e; font-weight: 500; font-size: 14px;
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); position: relative;
}

.auth-switch__link::after {
  content: ''; position: absolute; bottom: -2px; left: 0; width: 100%; height: 1px;
  background: #0f766e; transform: scaleX(0); transform-origin: right; transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

.auth-switch__link:hover { color: #115e59; }
.auth-switch__link:hover::after { transform: scaleX(1); transform-origin: left; background: #115e59; }

:global([data-theme="dark"]) .auth-panel__eyebrow { color: #cbd5e1; }
:global([data-theme="dark"]) .auth-panel__title { color: #f8fafc; }
:global([data-theme="dark"]) .auth-panel__sub { color: #94a3b8; }
:global([data-theme="dark"]) .input-label { color: #cbd5e1; }
:global([data-theme="dark"]) .input-field {
  background: rgba(255,255,255,0.05); border-bottom-color: rgba(255,255,255,0.10); color: #f1f5f9;
}
:global([data-theme="dark"]) .input-field::placeholder { color: #64748b; }
:global([data-theme="dark"]) .input-field:focus { border-bottom-color: rgba(138,202,186,0.8); box-shadow: 0 4px 12px -4px rgba(138,202,186,0.15); background: rgba(255,255,255,0.08); }
:global([data-theme="dark"]) .input-icon { color: #475569; }
:global([data-theme="dark"]) .input-field:focus + .input-icon, :global([data-theme="dark"]) .input-field:not(:placeholder-shown) + .input-icon { color: #8acaba; }
:global([data-theme="dark"]) .auth-check { color: #94a3b8; }
:global([data-theme="dark"]) .auth-check__box { background: rgba(0,0,0,0.40); border-color: rgba(255,255,255,0.12); }
:global([data-theme="dark"]) .auth-error { background: rgba(239,68,68,0.08); border-color: rgba(239,68,68,0.20); color: #fca5a5; }
:global([data-theme="dark"]) .auth-success { background: rgba(37,99,235,0.08); border-color: rgba(37,99,235,0.20); color: #93c5fd; }
:global([data-theme="dark"]) .auth-switch { color: #6b7280; }
</style>
