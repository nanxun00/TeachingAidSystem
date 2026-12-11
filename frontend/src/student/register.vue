<template>
  <div class="auth-page student-auth">
    <StudentAuthBackdrop />
    <div class="auth-side">
      <span class="deco"></span><span class="deco2"></span>
      <div class="auth-inner">
        <div class="brand"><div class="name">教学辅助系统<span>TEACHING ASSISTANT</span></div></div>
        <h1>加入我们<br>开启<em>智慧教学</em></h1>
        <p class="lead">创建账号，即可使用课程资源管理、智能题库、在线考试与学情分析等全部功能。</p>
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
        <h2>创建账号</h2>
        <div class="sub">填写以下信息完成注册，邮箱为必填项</div>
        <form id="regForm" novalidate @submit.prevent="doRegister">
          <div id="alert" class="alert" :class="{ show: !!err || !!ok, err: !!err, ok: !!ok }"><span class="dot"></span><span id="alertText">{{ err || ok }}</span></div>
          <div id="fName" class="field"><div class="input-wrap"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></svg></span><input id="name" v-model="form.name" class="input" type="text" placeholder=" " autocomplete="name" /><span class="float-label"><span class="req">*</span>姓名</span></div><div class="err">请输入姓名</div></div>
          <div id="fEmail" class="field"><div class="input-wrap"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></svg></span><input id="email" v-model="form.email" class="input" type="text" placeholder=" " autocomplete="username" /><span class="float-label"><span class="req">*</span>邮箱</span></div><div class="err">请输入正确的邮箱地址</div><div id="emailHint" class="hint">{{ emailHint }}</div></div>
          <div id="fEmailCode" class="field"><div class="input-wrap has-action"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m5 12 4 4L19 6" /></svg></span><input id="emailCode" v-model="form.emailCode" class="input" type="text" placeholder=" " maxlength="6" autocomplete="off" /><span class="float-label"><span class="req">*</span>邮箱验证码</span><button id="sendCode" class="send-btn" type="button" :disabled="countdown>0" @click="sendCode">{{ countdown > 0 ? countdown + 's 后重发' : '发送验证码' }}</button></div><div class="err">请输入邮箱验证码</div><div id="codeHint" class="hint">{{ codeHint }}</div></div>
          <div id="fCaptcha" class="field"><div class="input-wrap has-action"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m5 12 4 4L19 6" /></svg></span><input id="captcha" v-model="form.code" class="input" type="text" placeholder=" " maxlength="4" autocomplete="off" /><span class="float-label"><span class="req">*</span>图形验证码</span><canvas id="captchaImg" ref="captchaCanvas" class="captcha-img" width="112" height="40" title="点击刷新验证码" @click="loadCaptcha"></canvas></div><div class="err">请输入图形验证码</div><div id="captchaRefresh" class="captcha-tip" @click="loadCaptcha">看不清？点击图片刷新</div></div>
          <div id="fPwd" class="field"><div class="input-wrap"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="10" width="16" height="10" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /></svg></span><input id="pwd" v-model="form.password" class="input" type="password" placeholder=" " autocomplete="new-password" /><span class="float-label"><span class="req">*</span>密码（至少 6 位）</span></div><div class="err">密码至少 6 位</div></div>
          <div id="fPwd2" class="field"><div class="input-wrap"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m5 12 4 4L19 6" /></svg></span><input id="pwd2" v-model="form.confirm" class="input" type="password" placeholder=" " autocomplete="new-password" /><span class="float-label"><span class="req">*</span>确认密码</span></div><div class="err">两次密码不一致</div></div>
          <button class="btn wide" type="submit">注册</button>
        </form>
        <div class="auth-foot">已有账号？<a @click="router.push('/student/index')">返回登录</a></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import StudentAuthBackdrop from '@/components/StudentAuthBackdrop.vue'
import { eduApi } from '@/api'

const router = useRouter()
const captchaCanvas = ref<HTMLCanvasElement | null>(null)
const captchaId = ref('')
const form = reactive({ name: '', email: '', emailCode: '', code: '', password: '', confirm: '' })
const err = ref('')
const ok = ref('')
const countdown = ref(0)
const emailOk = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email))
const emailHint = computed(() => '邮箱将作为登录账号，请确保真实有效')
const codeHint = computed(() => countdown.value > 0 ? '验证码已发送，请查收邮箱' : '先填写邮箱，再点击发送验证码')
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
const sendCode = async () => {
  if (!emailOk.value) { err.value = '请先填写正确的邮箱'; return }
  try {
    await eduApi.studentEmailCode(form.email)
    err.value = ''
    countdown.value = 60
    const timer = window.setInterval(() => {
      countdown.value--
      if (countdown.value <= 0) window.clearInterval(timer)
    }, 1000)
  } catch (e: any) { err.value = e?.message || '验证码发送失败' }
}
const doRegister = async () => {
  if (!form.name.trim()) { err.value = '请输入姓名'; return }
  if (!emailOk.value) { err.value = '请输入正确的邮箱地址'; return }
  if (!form.emailCode) { err.value = '请输入邮箱验证码'; return }
  if (!form.code) { err.value = '请输入图形验证码'; return }
  if (form.password.length < 6) { err.value = '密码至少 6 位'; return }
  if (form.password !== form.confirm) { err.value = '两次密码不一致'; return }
  try {
    await eduApi.studentRegister({
      name: form.name, email: form.email, code: form.emailCode,
      password: form.password, captcha: form.code, captchaId: captchaId.value,
    })
    err.value = ''
    ok.value = '注册成功，即将返回登录'
    window.setTimeout(() => router.push('/student/index'), 600)
  } catch (e: any) {
    err.value = e?.message || '注册失败'
    void loadCaptcha()
  }
}
onMounted(loadCaptcha)
</script>

<style scoped src="@/styles/student-auth.css"></style>
