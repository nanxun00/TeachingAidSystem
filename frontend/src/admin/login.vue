<template>
  <div class="auth-wrap">
    <div class="auth-card">
      <div class="auth-brand">
        <h1>教学辅助系统</h1>
        <p>管理后台 · 教学数据一体化平台</p>
        <ul>
          <li>知识库与题库集中管理</li>
          <li>智能组卷与学情分析</li>
          <li>三端数据实时同步</li>
        </ul>
      </div>
      <div class="auth-form">
        <h2>管理员登录</h2>
        <p class="muted small">请使用管理员账号登录管理后台</p>
        <div class="field">
          <label>用户名</label>
          <input v-model="form.username" class="input" placeholder="请输入用户名" @keyup.enter="doLogin" />
        </div>
        <div class="field">
          <label>密码</label>
          <input v-model="form.password" type="password" class="input" placeholder="请输入密码" @keyup.enter="doLogin" />
        </div>
        <div class="field" v-if="captchaEnabled">
          <label>验证码</label>
          <div class="row">
            <input v-model="form.code" class="input" style="flex:1" placeholder="请输入验证码" @keyup.enter="doLogin" />
            <img v-if="captchaImg" :src="captchaImg" class="code" style="height:40px;cursor:pointer;object-fit:cover" @click="loadCaptcha" title="点击刷新" />
            <span v-else class="code" @click="loadCaptcha">刷新验证码</span>
          </div>
        </div>
        <label class="row small" style="gap:6px"><input v-model="form.remember" type="checkbox" /> 记住我</label>
        <div v-if="err" class="err">{{ err }}</div>
        <button class="btn btn-primary" style="width:100%;height:40px" @click="doLogin">立即登录</button>
        <div class="foot">
          <a @click="router.push('/teacher/login')">教师端登录</a>
          <a @click="router.push('/student/index')">学生端登录</a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { systemApi, setToken, encryptPassword } from '@/api'
import { connectAdmin } from '@/api/adminBootstrap'

const router = useRouter()
const form = reactive({ username: '', password: '', code: '', remember: true })
const captchaImg = ref('')
const captchaUuid = ref('')
const captchaEnabled = ref(true)
const err = ref('')
const loadCaptcha = async () => {
  try {
    const res: any = await systemApi.imageCaptcha()
    captchaEnabled.value = res?.isEnabled !== false
    captchaUuid.value = res?.uuid || ''
    captchaImg.value = res?.img ? (res.img.startsWith('data:') ? res.img : `data:image/png;base64,${res.img}`) : ''
  } catch { captchaEnabled.value = false }
}
onMounted(() => { void loadCaptcha() })
const doLogin = async () => {
  if (!form.username || !form.password) { err.value = '请输入账号和密码'; return }
  if (captchaEnabled.value && !form.code) { err.value = '请输入验证码'; return }
  err.value = ''
  try {
    const res: any = await systemApi.adminLogin({
      clientId: import.meta.env.VITE_CLIENT_ID,
      authType: 'ACCOUNT',
      username: form.username,
      password: encryptPassword(form.password),
      captcha: form.code,
      uuid: captchaUuid.value,
    })
    const token = res?.accessToken || res?.data?.accessToken
    if (!token) { err.value = '登录失败，请检查账号密码或验证码'; await loadCaptcha(); form.code = ''; return }
    setToken(token)
    await connectAdmin()
    router.push('/admin/index')
  } catch (e: any) {
    err.value = e?.message || '登录失败，请检查账号密码或验证码'
    form.code = ''
    await loadCaptcha()
  }
}
</script>

<style scoped>
.auth-wrap { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: linear-gradient(135deg, #e0e7ff 0%, #f1f5f9 50%, #dbeafe 100%); }
.auth-card { width: min(920px, 100%); display: grid; grid-template-columns: 1fr 1fr; background: #fff; border-radius: 18px; overflow: hidden; box-shadow: 0 24px 70px rgba(30,41,59,.16); }
.auth-brand { padding: 48px 40px; color: #fff; background: linear-gradient(150deg, #1e40af, #4338ca 60%, #6d28d9); }
.auth-brand .mark { width: 52px; height: 52px; border-radius: 14px; background: rgba(255,255,255,.18); display: grid; place-items: center; font-size: 26px; font-weight: 700; margin-bottom: 22px; }
.auth-brand h1 { font-size: 26px; }
.auth-brand p { opacity: .8; margin-top: 6px; }
.auth-brand ul { margin: 28px 0 0; padding: 0; list-style: none; }
.auth-brand li { margin: 12px 0; opacity: .92; }
.auth-brand li::before { content: '✓'; margin-right: 10px; }
.auth-brand .demo { margin-top: 36px; padding: 10px 14px; background: rgba(255,255,255,.12); border-radius: 8px; font-size: 13px; }
.auth-form { padding: 48px 44px; display: flex; flex-direction: column; gap: 16px; }
.auth-form h2 { font-size: 22px; color: var(--ink); }
.auth-form .field label { color: var(--ink-2); }
.code { width: 96px; height: 34px; display: grid; place-items: center; border-radius: 8px; cursor: pointer; user-select: none; font-weight: 700; letter-spacing: 3px; color: #4338ca; background: #eef2ff; border: 1px solid #c7d2fe; }
.err { color: var(--danger); background: #fef2f2; border: 1px solid #fecaca; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.foot { display: flex; justify-content: space-between; font-size: 13px; }
@media (max-width: 760px) { .auth-card { grid-template-columns: 1fr; } .auth-brand { padding: 28px; } .auth-form { padding: 28px; } }
</style>
