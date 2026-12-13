<template>
  <div class="page-root">
    <div class="card">
      <div class="brand">
        <div class="in">
          <span class="badge">教师端 · TEACHER PORTAL</span>
          <h1>教学辅助<span>系统</span></h1>
          <p>管理班级与学生，维护知识库与题库，用 AI 洞察每一位学生的学习状况。</p>
        </div>
      </div>
      <div class="formbox">
        <h2>登录教师端</h2>
        <div class="sub">请使用教师账号登录以继续</div>
        <form @submit.prevent="doLogin">
          <div class="field"><label>账号</label><input v-model="form.username" class="input" placeholder="请输入教师账号" /></div>
          <div class="field"><label>密码</label><input v-model="form.password" class="input" type="password" placeholder="请输入密码" /></div>
          <div class="field"><label>验证码</label><div class="captcha-row"><input v-model="form.code" class="input" placeholder="请输入验证码" /><canvas ref="captchaCanvas" class="captcha" width="112" height="42" @click="loadCaptcha"></canvas></div></div>
          <div class="row"><label class="chk"><input v-model="form.remember" type="checkbox" />记住我</label><a @click="router.push('/student/index')">学生端登录</a></div>
          <div class="err">{{ err }}</div>
          <button class="btn" type="submit">立即登录</button>
        </form>
        <div class="foot">© 2026 教学辅助系统 · 让教与学更简单</div>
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

const drawImage = (src: string) => {
  const ctx = captchaCanvas.value?.getContext('2d')
  if (!ctx) return
  const img = new Image()
  img.onload = () => ctx.drawImage(img, 0, 0, 112, 42)
  img.src = src.startsWith('data:') ? src : `data:image/png;base64,${src}`
}
const loadCaptcha = async () => {
  try {
    const c: any = await eduApi.teacherCaptcha()
    captchaId.value = c.captchaId || ''
    drawImage(c.image || '')
  } catch (e: any) { err.value = e?.message || '验证码加载失败' }
}
const doLogin = async () => {
  if (!form.username || !form.password) { err.value = '请输入账号和密码'; return }
  err.value = ''
  try {
    const res: any = await eduApi.teacherLogin({ username: form.username, password: form.password, captcha: form.code, captchaId: captchaId.value })
    const token = res?.token || res?.data?.token
    if (!token) { err.value = '登录失败，请检查账号密码或验证码'; return }
    setToken(token)
    await connectBackend()
    router.push('/teacher/index')
  } catch (e: any) {
    err.value = e?.message || '登录失败'
    void loadCaptcha()
  }
}
onMounted(loadCaptcha)
</script>

<style scoped src="@/styles/teacher/login.css"></style>
