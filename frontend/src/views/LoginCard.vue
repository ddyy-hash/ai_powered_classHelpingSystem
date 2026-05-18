<template>
  <div class="login-card-container">
    <button class="login-card-close" @click="$emit('close')">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
      </svg>
    </button>
    <div class="login-card">
      <div class="login-header">
        <h2>欢迎回来</h2>
        <p>登录您的账号继续学习</p>
      </div>
      <form @submit.prevent="handleLogin">
        <div class="form-group">
          <label>用户名 / 邮箱</label>
          <div class="input-wrapper">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
              <circle cx="12" cy="7" r="4"/>
            </svg>
            <input v-model="form.username" type="text" placeholder="请输入用户名或邮箱" required>
          </div>
        </div>
        <div class="form-group">
          <label>密码</label>
          <div class="input-wrapper">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
              <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
            </svg>
            <input v-model="form.password" :type="showPassword ? 'text' : 'password'" placeholder="请输入密码" required>
            <button type="button" class="toggle-password" @click="showPassword = !showPassword">
              <svg v-if="showPassword" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/>
                <line x1="1" y1="1" x2="23" y2="23"/>
              </svg>
              <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                <circle cx="12" cy="12" r="3"/>
              </svg>
            </button>
          </div>
        </div>
        <div class="form-options">
          <label class="checkbox">
            <input type="checkbox" v-model="form.remember">
            <span>记住我</span>
          </label>
          <a href="#" class="forgot-link">忘记密码？</a>
        </div>
        <button type="submit" class="btn-login" :disabled="loading">
          <span v-if="!loading">登录</span>
          <div v-else class="spinner"></div>
        </button>
        <div v-if="error" class="error-message">{{ error }}</div>
      </form>
      <div class="login-footer">
        <p>还没有账号？ <router-link to="/register">立即注册</router-link></p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const emit = defineEmits(['close'])
const router = useRouter()
const authStore = useAuthStore()

const form = reactive({ username: '', password: '', remember: false })
const showPassword = ref(false)
const loading = ref(false)
const error = ref('')

const handleLogin = async () => {
  loading.value = true
  error.value = ''

  const result = await authStore.login({
    username: form.username,
    password: form.password
  })

  loading.value = false

  if (result.success) {
    emit('close')
    router.push('/')
  } else {
    error.value = result.message || '登录失败，请检查用户名和密码'
  }
}
</script>

<style scoped>
.login-card-container {
  position: relative;
  width: 100%;
  max-width: 440px;
  animation: slideUp 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes slideUp {
  from { opacity: 0; transform: translateY(20px); filter: blur(4px); }
  to { opacity: 1; transform: translateY(0); filter: blur(0); }
}

/* ── Clean Elegant Light Card Style ── */
.login-card {
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(40px) saturate(200%);
  -webkit-backdrop-filter: blur(40px) saturate(200%);
  border-radius: 24px;
  padding: 40px;
  box-shadow:
    0 10px 40px -10px rgba(0, 0, 0, 0.08),
    0 0 0 1px rgba(0, 0, 0, 0.03);
  transition: transform 0.6s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}

.login-card:hover {
  transform: translateY(-2px);
  box-shadow:
    0 20px 60px -15px rgba(0, 0, 0, 0.12),
    0 0 0 1px rgba(0, 0, 0, 0.04);
}

.login-card-close {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: #64748b;
  cursor: pointer;
  transition: all 0.3s ease;
  z-index: 10;
  background: none;
  border: none;
}

.login-card-close:hover {
  background: rgba(0,0,0,0.05);
  color: #334155;
  transform: rotate(90deg);
}

.login-header {
  text-align: center;
  margin-bottom: 36px;
}

.login-header h2 {
  font-family: var(--font-display);
  font-size: 32px;
  font-weight: 500;
  color: #1e293b;
  margin-bottom: 8px;
  letter-spacing: -0.02em;
}

.login-header p {
  color: #64748b;
  font-size: 14px;
  font-weight: 400;
  line-height: 1.6;
}

.form-group {
  margin-bottom: 24px;
}

.form-group label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  color: #475569;
  letter-spacing: 0.01em;
  margin-bottom: 8px;
}

.input-wrapper {
  position: relative;
  display: flex;
  align-items: center;
}

.input-wrapper svg {
  position: absolute;
  left: 16px;
  color: #94a3b8;
  transition: color 0.4s ease;
}

.input-wrapper input {
  width: 100%;
  padding: 14px 16px 14px 44px;
  border: 1px solid transparent;
  border-bottom: 1px solid #e2e8f0;
  border-radius: 8px 8px 0 0;
  background: rgba(241, 245, 249, 0.6);
  font-size: 15px;
  color: #1e293b;
  font-weight: 400;
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1);
  outline: none;
}

.input-wrapper input::placeholder { color: #94a3b8; font-weight: 300; transition: opacity 0.3s; }
.input-wrapper input:focus::placeholder { opacity: 0; }

.input-wrapper input:focus {
  background: #ffffff;
  border-bottom-color: #0f766e;
  box-shadow: 0 4px 12px -4px rgba(15, 118, 110, 0.1);
}
.input-wrapper input:focus + svg, .input-wrapper input:not(:placeholder-shown) + svg { color: #0f766e; }

.toggle-password {
  position: absolute;
  right: 12px;
  background: none;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  padding: 4px;
  transition: color 0.3s ease;
}

.toggle-password:hover {
  color: #475569;
}

.form-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: #64748b;
  font-size: 13px;
  transition: color 0.2s;
}

.checkbox:hover {
  color: #334155;
}

.checkbox input {
  display: none;
}

.checkbox span::before {
  content: ''; display: inline-block; width: 16px; height: 16px;
  border-radius: 4px; border: 1px solid #cbd5e1; background: #fff;
  vertical-align: middle; margin-right: 8px; transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.checkbox input:checked + span::before {
  background: #0f766e; border-color: #0f766e;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='20 6 9 17 4 12'%3E%3C/polyline%3E%3C/svg%3E");
  background-size: 12px; background-position: center; background-repeat: no-repeat;
}

.forgot-link {
  color: #0f766e;
  font-size: 13px;
  text-decoration: none;
  font-weight: 500;
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
  position: relative;
}

.forgot-link::after {
  content: ''; position: absolute; bottom: -2px; left: 0; width: 100%; height: 1px;
  background: #0f766e; transform: scaleX(0); transform-origin: right; transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

.forgot-link:hover {
  color: #115e59;
}
.forgot-link:hover::after {
  transform: scaleX(1); transform-origin: left; background: #115e59;
}

.btn-login {
  width: 100%;
  padding: 15px 20px;
  background: #0f766e;
  color: #ffffff;
  border: none;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 500;
  letter-spacing: 0.02em;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(15, 118, 110, 0.2);
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

.btn-login:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(15, 118, 110, 0.3);
  background: #115e59;
}

.btn-login:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.spinner {
  width: 20px;
  height: 20px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin: 0 auto;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-message {
  margin-top: 12px;
  padding: 12px 16px;
  background: #fef2f2;
  color: #dc2626;
  border: 1px solid #fecaca;
  border-radius: 10px;
  font-size: 13px;
  text-align: center;
}

.login-footer {
  margin-top: 24px;
  text-align: center;
  color: #64748b;
  font-size: 14px;
  font-weight: 400;
}

.login-footer a {
  color: #0f766e;
  font-weight: 500;
  text-decoration: none;
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
  position: relative;
}

.login-footer a::after {
  content: ''; position: absolute; bottom: -2px; left: 0; width: 100%; height: 1px;
  background: #0f766e; transform: scaleX(0); transform-origin: right; transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

.login-footer a:hover {
  color: #115e59;
}
.login-footer a:hover::after {
  transform: scaleX(1); transform-origin: left; background: #115e59;
}

/* Dark Mode Overrides */
:global([data-theme="dark"]) .login-card {
  background: rgba(20, 20, 22, 0.85);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(255, 255, 255, 0.05) inset;
}
:global([data-theme="dark"]) .login-card:hover {
  box-shadow: 0 24px 48px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(255, 255, 255, 0.08) inset;
}
:global([data-theme="dark"]) .login-header h2 { color: #f8fafc; }
:global([data-theme="dark"]) .login-header p { color: #94a3b8; }
:global([data-theme="dark"]) .input-wrapper input {
  background: rgba(255,255,255,0.05); border-bottom-color: rgba(255,255,255,0.10); color: #f1f5f9;
}
:global([data-theme="dark"]) .input-wrapper input::placeholder { color: #64748b; }
:global([data-theme="dark"]) .input-wrapper input:focus { border-bottom-color: rgba(138,202,186,0.8); box-shadow: 0 4px 12px -4px rgba(138,202,186,0.15); background: rgba(255,255,255,0.08); }
:global([data-theme="dark"]) .input-wrapper svg { color: #475569; }
:global([data-theme="dark"]) .input-wrapper input:focus + svg, :global([data-theme="dark"]) .input-wrapper input:not(:placeholder-shown) + svg { color: #8acaba; }
</style>
