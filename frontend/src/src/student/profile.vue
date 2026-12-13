<template>
  <StudentShell title="个人空间">
    <div class="page-head"><div><div class="page-title">个人空间</div><div class="page-sub">我的学习档案</div></div><button class="btn" @click="logout">退出登录</button></div>
    <div class="grid" style="grid-template-columns:300px 1fr;align-items:start">
      <div class="card"><div class="card-body" style="text-align:center;padding:34px 20px">
        <div class="big-avatar">{{ user.name.slice(0,1) }}</div><h3 style="margin-top:14px;color:var(--ink)">{{ user.name }}</h3>
        <div class="tag tag-purple" style="margin-top:8px">{{ user.role }}</div>
        <div class="hr"></div>
        <div class="row" style="justify-content:space-between;padding:6px 0"><span class="muted">邮箱</span><b>{{ user.email }}</b></div>
        <div style="margin-top:16px"><div v-for="s in studyStats" :key="s.label" class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line)"><span class="muted">{{ s.label }}</span><b>{{ s.value }}</b></div></div>
      </div></div>
      <div class="card"><div class="card-head"><span class="card-title">基本信息</span></div><div class="card-body"><div class="grid g2" style="gap:14px">
        <div class="field"><label>姓名</label><input class="input" :value="user.name" disabled /></div>
        <div class="field"><label>邮箱</label><input class="input" :value="user.email" disabled /></div>
        <div class="field"><label>身份</label><input class="input" :value="user.role" disabled /></div>
        <div class="field"><label>登录时间</label><input class="input" :value="user.loginTime" disabled /></div>
      </div>
      <div class="card-head" style="border:1px solid var(--line);border-radius:10px;margin-top:20px;padding:12px 14px"><span class="card-title">快速入口</span></div>
      <div class="grid g3" style="margin-top:12px;gap:10px"><button v-for="e in entries" :key="e.path" class="btn" @click="router.push(e.path)">{{ e.name }}</button></div>
      </div></div>
    </div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore } from '@/stores/demoData'
const router = useRouter()
const user = studentStore.currentUser
const studyStats = computed(() => [
  { label: '测试次数', value: studentStore.records.length },
  { label: '平均得分', value: Math.round(studentStore.records.reduce((s, r) => s + r.score, 0) / Math.max(1, studentStore.records.length)) },
  { label: '知识库资料', value: studentStore.kb.mats.length },
])
const entries = [
  { name: '我的知识库', path: '/student/knowledge.html' }, { name: '题库', path: '/student/question-bank.html' },
  { name: '智能组卷', path: '/student/paper-gen.html' }, { name: '测试中心', path: '/student/test-center.html' },
  { name: '学情分析', path: '/student/learning-analysis.html' }, { name: '知识图谱', path: '/student/graph.html' },
]
const logout = () => router.push('/student/index.html')
</script>

<style scoped>
.big-avatar { width: 84px; height: 84px; margin: 0 auto; border-radius: 50%; display: grid; place-items: center; font-size: 34px; font-weight: 700; color: #fff; background: linear-gradient(135deg, #c4b5fd, #60a5fa); }
.hr { height: 1px; background: var(--line); margin: 18px 0; }
@media (max-width: 900px) { .grid { grid-template-columns: 1fr !important; } }
</style>
