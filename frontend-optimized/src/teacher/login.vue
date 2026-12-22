<template>
  <div class="lu-page">
    <div class="lu-card">
      <div class="lu-brand">
        <div class="lu-brand-in">
          <div class="hero-school">太原理工大学</div>
          <div class="hero-slogan">让教学更从容<br><em>让成长看得见</em></div>
          <div class="hero-sub">备课 · 组卷 · 测评 · 学情分析，一个平台全覆盖</div>
        </div>
      </div>
      <div class="lu-form">
        <div class="lu-welcome">Welcome</div>
        <h2>教学辅助系统</h2>
        <div class="lu-sub">请使用教师账号登录以继续</div>
        <form @submit.prevent="doLogin" novalidate>
          <div class="lu-field">
            <div class="lu-input-wrap" :class="{ 'is-error': errors.username }">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21a8 8 0 0 0-16 0"/><circle cx="12" cy="7" r="4"/></svg>
              <input id="t-user" v-model="form.username" class="lu-input" placeholder="请输入教师账号" autocomplete="username" @input="errors.username = ''" />
            </div>
            <span v-if="errors.username" class="lu-field-err">{{ errors.username }}</span>
          </div>
          <div class="lu-field">
            <div class="lu-input-wrap" :class="{ 'is-error': errors.password }">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>
              <input id="t-pwd" v-model="form.password" class="lu-input" type="password" placeholder="请输入密码" autocomplete="current-password" @input="errors.password = ''" />
            </div>
            <span v-if="errors.password" class="lu-field-err">{{ errors.password }}</span>
          </div>
          <div class="lu-row lu-links">
            <a @click="router.push('/student/register')">注册账号</a>
            <a @click="forgotTip = '忘记密码请联系管理员重置'">忘记密码？</a>
          </div>
          <div v-if="forgotTip" class="lu-tip">{{ forgotTip }}</div>
          <div class="lu-field">
            <div class="lu-captcha">
              <div class="lu-input-wrap" :class="{ 'is-error': errors.code }">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h4"/></svg>
                <input id="t-code" v-model="form.code" class="lu-input" placeholder="请输入验证码" maxlength="6" @input="errors.code = ''" />
              </div>
              <canvas ref="captchaCanvas" width="112" height="42" title="点击刷新" @click="loadCaptcha"></canvas>
            </div>
            <span v-if="errors.code" class="lu-field-err">{{ errors.code }}</span>
          </div>
          <div v-if="err" class="lu-err" role="alert">{{ err }}</div>
          <button class="lu-btn" type="submit" :disabled="loading" :class="{ 'is-loading': loading }">{{ loading ? '登录中…' : '立即登录' }}</button>
        </form>
        <div class="lu-switch-row"><a @click="router.push('/admin/login')">管理端</a><a @click="router.push('/student/index')">学生端</a></div>
        <div class="lu-foot">© 2026 教学辅助系统 · 让教与学更简单</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { eduApi, setToken } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const router = useRouter()
const captchaCanvas = ref<HTMLCanvasElement | null>(null)
const captchaId = ref('')
const form = reactive({ username: '', password: '', code: '', remember: true })
const err = ref('')
const loading = ref(false)
const forgotTip = ref('')
const errors = reactive({ username: '', password: '', code: '' })

const validate = () => {
  errors.username = form.username.trim() ? '' : '请输入教师账号'
  errors.password = !form.password ? '请输入密码' : (form.password.length < 6 ? '密码至少 6 位' : '')
  errors.code = form.code.trim() ? '' : '请输入验证码'
  return !errors.username && !errors.password && !errors.code
}

const loadCaptcha = async () => {
  try {
    const c: any = await eduApi.teacherCaptcha()
    captchaId.value = c.captchaId || ''
    const src = c.image || ''
    const data = src.startsWith('data:') ? src : `data:image/png;base64,${src}`
    const ctx = captchaCanvas.value?.getContext('2d')
    const img = new Image()
    img.onload = () => ctx?.drawImage(img, 0, 0, 112, 42)
    img.src = data
  } catch (e: any) { err.value = e?.message || '验证码加载失败' }
}

const doLogin = async () => {
  if (loading.value || !validate()) return
  err.value = ''
  loading.value = true
  try {
    const res: any = await eduApi.teacherLogin({ username: form.username, password: form.password, captcha: form.code, captchaId: captchaId.value })
    const token = res?.token || res?.data?.token
    if (!token) { err.value = '登录失败，请检查账号密码或验证码'; void loadCaptcha(); form.code = ''; return }
    setToken(token)
    await connectBackend()
    router.push('/teacher/index')
  } catch (e: any) {
    err.value = e?.message || '登录失败，请稍后重试'
    void loadCaptcha()
  } finally {
    loading.value = false
  }
}

onMounted(loadCaptcha)
</script>

<style scoped src="@/styles/login-unified.css"></style>
