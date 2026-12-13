<template>
  <div class="auth-wrap">
    <div class="auth-card">
      <div class="auth-brand">
        <div class="mark">教</div>
        <h1>教师工作台</h1>
        <p>班级 · 知识库 · 题库试卷一体化</p>
        <ul><li>班级学生与资料发布</li><li>三级知识库维护</li><li>试卷命制与学情洞察</li></ul>
        <div class="demo">演示账号 teacher / teacher123</div>
      </div>
      <div class="auth-form">
        <h2>教师登录</h2><p class="muted small">请输入教师账号进入工作台</p>
        <div class="field"><label>账号</label><input v-model="form.username" class="input" placeholder="请输入账号" @keyup.enter="doLogin" /></div>
        <div class="field"><label>密码</label><input v-model="form.password" type="password" class="input" placeholder="请输入密码" @keyup.enter="doLogin" /></div>
        <div class="field"><label>验证码</label><div class="row"><input v-model="form.code" class="input" style="flex:1" placeholder="请输入验证码" /><span class="code" @click="genCode">{{ code }}</span></div></div>
        <label class="row small" style="gap:6px"><input v-model="form.remember" type="checkbox" /> 记住我</label>
        <div v-if="err" class="err">{{ err }}</div>
        <button class="btn btn-primary" style="width:100%;height:40px" @click="doLogin">登录</button>
        <div class="foot"><a @click="router.push('/admin/login.html')">管理端登录</a><a @click="router.push('/student/index.html')">学生端登录</a></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
const router = useRouter()
const form = reactive({ username: 'teacher', password: 'teacher123', code: '', remember: true })
const code = ref(''); const err = ref('')
const genCode = () => { const s = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; code.value = Array.from({ length: 4 }, () => s[Math.floor(Math.random() * s.length)]).join('') }
const doLogin = () => {
  if (form.username !== 'teacher' || form.password !== 'teacher123') { err.value = '账号或密码错误'; return }
  if (form.code.toUpperCase() !== code.value.toUpperCase()) { err.value = '验证码错误'; return }
  err.value = ''; router.push('/teacher/index.html')
}
genCode()
</script>

<style scoped>
.auth-wrap { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: linear-gradient(135deg, #ccfbf1, #f1f5f9 55%, #dbeafe); }
.auth-card { width: min(900px, 100%); display: grid; grid-template-columns: 1fr 1fr; background: #fff; border-radius: 18px; overflow: hidden; box-shadow: 0 24px 70px rgba(15,118,110,.16); }
.auth-brand { padding: 46px 40px; color: #fff; background: linear-gradient(150deg, #0f766e, #0e7490 60%, #1d4ed8); }
.auth-brand .mark { width: 52px; height: 52px; border-radius: 14px; background: rgba(255,255,255,.18); display: grid; place-items: center; font-size: 26px; font-weight: 700; margin-bottom: 22px; }
.auth-brand h1 { font-size: 26px; } .auth-brand p { opacity: .8; margin-top: 6px; }
.auth-brand ul { margin: 28px 0 0; padding: 0; list-style: none; } .auth-brand li { margin: 12px 0; opacity: .92; } .auth-brand li::before { content: '✓'; margin-right: 10px; }
.auth-brand .demo { margin-top: 34px; padding: 10px 14px; background: rgba(255,255,255,.12); border-radius: 8px; font-size: 13px; }
.auth-form { padding: 46px 42px; display: flex; flex-direction: column; gap: 16px; }
.auth-form h2 { font-size: 22px; color: var(--ink); }
.code { width: 96px; height: 34px; display: grid; place-items: center; border-radius: 8px; cursor: pointer; user-select: none; font-weight: 700; letter-spacing: 3px; color: #0f766e; background: #f0fdfa; border: 1px solid #99f6e4; }
.err { color: var(--danger); background: #fef2f2; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.foot { display: flex; justify-content: space-between; font-size: 13px; }
@media (max-width: 760px) { .auth-card { grid-template-columns: 1fr; } }
</style>
