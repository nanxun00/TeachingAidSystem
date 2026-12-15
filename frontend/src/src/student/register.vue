<template>
  <div class="auth-wrap">
    <div class="auth-card">
      <div class="auth-brand"><div class="mark">学</div><h1>加入智慧学习空间</h1><p>注册后即可使用全部学习功能</p><ul><li>免费访问结构化知识库</li><li>在线测试与即时评分</li><li>个人学情报告</li></ul></div>
      <div class="auth-form">
        <h2>学生注册</h2><p class="muted small">请使用学校邮箱完成注册</p>
        <div class="field"><label>姓名</label><input v-model="form.name" class="input" placeholder="请输入姓名" /></div>
        <div class="field"><label>邮箱</label><input v-model="form.email" class="input" placeholder="如 lihua@stu.edu.cn" /></div>
        <div class="field"><label>邮箱验证码</label><div class="row"><input v-model="form.emailCode" class="input" style="flex:1" placeholder="请输入邮箱验证码" /><button class="btn" :disabled="countdown>0" @click="sendCode">{{ countdown>0 ? countdown+'s 后重发' : '发送验证码' }}</button></div></div>
        <div class="field"><label>图形验证码</label><div class="row"><input v-model="form.code" class="input" style="flex:1" placeholder="请输入验证码" /><span class="code" @click="genCode">{{ code }}</span></div></div>
        <div class="field"><label>密码</label><input v-model="form.password" type="password" class="input" placeholder="至少 6 位" /></div>
        <div class="field"><label>确认密码</label><input v-model="form.confirm" type="password" class="input" placeholder="再次输入密码" /></div>
        <div v-if="err" class="err">{{ err }}</div><div v-if="ok" class="ok">{{ ok }}</div>
        <button class="btn btn-primary" style="width:100%;height:40px" @click="doRegister">注册</button>
        <div class="foot">已有账号？<a @click="router.push('/student/index.html')">返回登录</a></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
const router = useRouter()
const form = reactive({ name: '', email: '', emailCode: '', code: '', password: '', confirm: '' })
const code = ref(''); const err = ref(''); const ok = ref(''); const countdown = ref(0)
const genCode = () => { const s = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; code.value = Array.from({ length: 4 }, () => s[Math.floor(Math.random() * s.length)]).join('') }
const sendCode = () => {
  if (!form.email.includes('@')) { err.value = '请先输入正确的邮箱'; return }
  err.value = ''; ok.value = '验证码已发送（演示：123456）'; countdown.value = 60
  const t = window.setInterval(() => { countdown.value--; if (countdown.value <= 0) window.clearInterval(t) }, 1000)
}
const doRegister = () => {
  if (!form.name || !form.email.includes('@')) { err.value = '请填写姓名与正确邮箱'; return }
  if (form.emailCode !== '123456') { err.value = '邮箱验证码错误（演示为 123456）'; return }
  if (form.code.toUpperCase() !== code.value.toUpperCase()) { err.value = '图形验证码错误'; return }
  if (form.password.length < 6) { err.value = '密码至少 6 位'; return }
  if (form.password !== form.confirm) { err.value = '两次密码不一致'; return }
  err.value = ''; ok.value = '注册成功，即将跳转登录页…'
  window.setTimeout(() => router.push('/student/index.html'), 800)
}
genCode()
</script>

<style scoped>
.auth-wrap { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: linear-gradient(135deg, #ede9fe, #f1f5f9 55%, #dbeafe); }
.auth-card { width: min(920px, 100%); display: grid; grid-template-columns: 1fr 1fr; background: #fff; border-radius: 18px; overflow: hidden; box-shadow: 0 24px 70px rgba(91,33,182,.16); }
.auth-brand { padding: 46px 40px; color: #fff; background: linear-gradient(150deg, #6d28d9, #4338ca 60%, #2563eb); }
.auth-brand .mark { width: 52px; height: 52px; border-radius: 14px; background: rgba(255,255,255,.18); display: grid; place-items: center; font-size: 26px; font-weight: 700; margin-bottom: 22px; }
.auth-brand h1 { font-size: 25px; } .auth-brand p { opacity: .82; margin-top: 6px; } .auth-brand ul { margin: 26px 0 0; padding: 0; list-style: none; } .auth-brand li { margin: 12px 0; } .auth-brand li::before { content: '✓'; margin-right: 10px; }
.auth-form { padding: 34px 42px; display: flex; flex-direction: column; gap: 12px; }
.auth-form h2 { font-size: 22px; color: var(--ink); }
.code { width: 96px; height: 34px; display: grid; place-items: center; border-radius: 8px; cursor: pointer; user-select: none; font-weight: 700; letter-spacing: 3px; color: #6d28d9; background: #f5f3ff; border: 1px solid #ddd6fe; }
.err { color: var(--danger); background: #fef2f2; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.ok { color: var(--success); background: #ecfdf5; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.foot { text-align: center; font-size: 13px; }
@media (max-width: 760px) { .auth-card { grid-template-columns: 1fr; } }
</style>
