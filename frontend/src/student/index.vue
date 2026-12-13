<template>
  <div class="auth-page student-auth">
    <StudentAuthBackdrop />
    <div class="auth-side">
      <span class="deco"></span><span class="deco2"></span>
      <div class="auth-inner">
        <div class="brand"><div class="name">教学辅助系统<span>TEACHING ASSISTANT</span></div></div>
        <h1>让教学更<em>高效</em><br>让学习更<em>精准</em></h1>
        <p class="lead">从课程资源到知识图谱，从智能题库到自动阅卷，一站式串联教学全流程，用数据驱动每一个教学决策。</p>
        <ul class="features">
          <li>课程资源与知识图谱，知识点一目了然</li>
          <li>智能题库与组卷，在线作答实时出分</li>
          <li>学情数据分析，生成个性化学习建议</li>
        </ul>
      </div>
      <div class="foot">© 2026 教学辅助系统 · 让教与学更简单</div>
    </div>
    <div class="auth-panel">
      <div class="auth-box">
        <h2>欢迎回来</h2>
        <div class="sub">登录你的账号，继续教与学的旅程</div>
        <form id="loginForm" novalidate @submit.prevent="doLogin">
          <div id="alert" class="alert" :class="{ show: !!err, err: !!err }"><span class="dot"></span><span id="alertText">{{ err }}</span></div>
          <div id="fEmail" class="field">
            <div class="input-wrap"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></svg></span><input id="email" v-model="form.email" class="input" type="text" placeholder=" " autocomplete="username" /><span class="float-label">邮箱</span></div>
            <div class="err">请输入正确的邮箱地址</div>
          </div>
          <div id="fPwd" class="field">
            <div class="input-wrap"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="10" width="16" height="10" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /></svg></span><input id="pwd" v-model="form.password" class="input" type="password" placeholder=" " autocomplete="current-password" /><span class="float-label">密码</span></div>
            <div class="err">请输入密码</div>
          </div>
          <div id="fCaptcha" class="field">
            <div class="input-wrap has-action"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m5 12 4 4L19 6" /></svg></span><input id="captcha" v-model="form.code" class="input" type="text" placeholder=" " maxlength="4" autocomplete="off" /><span class="float-label">图形验证码</span><canvas id="captchaImg" ref="captchaCanvas" class="captcha-img" width="112" height="40" title="点击刷新验证码" @click="loadCaptcha"></canvas></div>
            <div class="err">请输入图形验证码</div>
            <div id="captchaRefresh" class="captcha-tip" @click="loadCaptcha">看不清？点击图片刷新</div>
          </div>
          <button class="btn wide" type="submit">登录</button>
        </form>
        <div class="auth-foot">还没有账号？<a @click="router.push('/student/register')">立即注册</a></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import StudentAuthBackdrop from '@/components/StudentAuthBackdrop.vue'
import { eduApi, setToken } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const router = useRouter()
const captchaCanvas = ref<HTMLCanvasElement | null>(null)
const captchaId = ref('')
const form = reactive({ email: '', password: '', code: '' })
const err = ref('')

const drawImage = (src: string) => {
  const ctx = captchaCanvas.value?.getContext('2d')
  if (!ctx) return
  const img = new Image()
  img.onload = () => ctx.drawImage(img, 0, 0, 112, 40)
  img.src = src.startsWith('data:') ? src : `data:image/png;base64,${src}`
}
const loadCaptcha = async () => {
  try {
    const c: any = await eduApi.studentCaptcha()
    captchaId.value = c.captchaId || ''
    drawImage(c.image || '')
  } catch (e: any) { err.value = e?.message || '验证码加载失败' }
}
const doLogin = async () => {
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) { err.value = '请输入正确的邮箱地址'; return }
  if (!form.password) { err.value = '请输入密码'; return }
  err.value = ''
  try {
    const res: any = await eduApi.studentLogin({ email: form.email, password: form.password, captcha: form.code, captchaId: captchaId.value })
    const token = res?.token || res?.data?.token
    if (!token) { err.value = '登录失败，请检查邮箱、密码或验证码'; return }
    setToken(token)
    await connectBackend()
    router.push('/student/learning-analysis')
  } catch (e: any) {
    err.value = e?.message || '登录失败'
    void loadCaptcha()
  }
}
onMounted(loadCaptcha)
</script>

<style scoped src="@/styles/student-auth.css"></style>
