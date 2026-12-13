<template>
  <div class="auth-wrap">
    <div class="auth-card">
      <div class="auth-brand">
        <div class="mark">学</div><h1>智慧学习空间</h1><p>知识库 · 题库 · 智能组卷 · 学情分析</p>
        <div class="features"><div v-for="f in features" :key="f.t"><span class="fi">{{ f.i }}</span><div><b>{{ f.t }}</b><div class="small">{{ f.d }}</div></div></div></div>
      </div>
      <div class="auth-form">
        <h2>学生登录</h2><p class="muted small">使用学校邮箱登录学习空间</p>
        <div class="field"><label>邮箱</label><input v-model="form.email" class="input" placeholder="如 lihua@stu.edu.cn" @keyup.enter="doLogin" /></div>
        <div class="field"><label>密码</label><input v-model="form.password" type="password" class="input" placeholder="请输入密码" @keyup.enter="doLogin" /></div>
        <div class="field"><label>图形验证码</label><div class="row"><input v-model="form.code" class="input" style="flex:1" placeholder="请输入验证码" @keyup.enter="doLogin" /><span class="code" @click="genCode">{{ code }}</span></div></div>
        <div v-if="err" class="err">{{ err }}</div>
        <button class="btn btn-primary" style="width:100%;height:40px" @click="doLogin">登录</button>
        <div class="foot">还没有账号？<a @click="router.push('/student/register.html')">立即注册</a></div>
        <div class="quick" @click="quickLogin">演示账号一键登录 →</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
const router = useRouter()
const form = reactive({ email: 'lihua@stu.edu.cn', password: '123456', code: '' })
const code = ref(''); const err = ref('')
const genCode = () => { const s = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; code.value = Array.from({ length: 4 }, () => s[Math.floor(Math.random() * s.length)]).join('') }
const features = [
  { i: '▣', t: '结构化知识库', d: '课程-章节-知识点三级沉淀' },
  { i: '📝', t: '智能组卷测试', d: 'AI 检索组卷，即时评分' },
  { i: '▤', t: '可视化学情', d: '雷达图与趋势一眼看懂' },
]
const doLogin = () => {
  if (!form.email.includes('@')) { err.value = '请输入正确的邮箱'; return }
  if (!form.password) { err.value = '请输入密码'; return }
  if (form.code.toUpperCase() !== code.value.toUpperCase()) { err.value = '验证码错误'; return }
  err.value = ''; router.push('/student/knowledge.html')
}
const quickLogin = () => { form.code = code.value; doLogin() }
genCode()
</script>

<style scoped>
.auth-wrap { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: linear-gradient(135deg, #ede9fe, #f1f5f9 55%, #dbeafe); }
.auth-card { width: min(920px, 100%); display: grid; grid-template-columns: 1fr 1fr; background: #fff; border-radius: 18px; overflow: hidden; box-shadow: 0 24px 70px rgba(91,33,182,.16); }
.auth-brand { padding: 46px 40px; color: #fff; background: linear-gradient(150deg, #6d28d9, #4338ca 60%, #2563eb); }
.auth-brand .mark { width: 52px; height: 52px; border-radius: 14px; background: rgba(255,255,255,.18); display: grid; place-items: center; font-size: 26px; font-weight: 700; margin-bottom: 22px; }
.auth-brand h1 { font-size: 26px; } .auth-brand p { opacity: .82; margin-top: 6px; }
.features { margin-top: 28px; } .features > div { display: flex; gap: 12px; align-items: center; margin: 16px 0; }
.fi { width: 36px; height: 36px; flex: none; border-radius: 9px; background: rgba(255,255,255,.16); display: grid; place-items: center; font-size: 17px; }
.auth-form { padding: 46px 42px; display: flex; flex-direction: column; gap: 16px; }
.auth-form h2 { font-size: 22px; color: var(--ink); }
.code { width: 96px; height: 34px; display: grid; place-items: center; border-radius: 8px; cursor: pointer; user-select: none; font-weight: 700; letter-spacing: 3px; color: #6d28d9; background: #f5f3ff; border: 1px solid #ddd6fe; }
.err { color: var(--danger); background: #fef2f2; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.foot { text-align: center; font-size: 13px; } .quick { text-align: center; font-size: 12px; color: var(--ink-3); cursor: pointer; } .quick:hover { color: var(--primary); }
@media (max-width: 760px) { .auth-card { grid-template-columns: 1fr; } }
</style>
