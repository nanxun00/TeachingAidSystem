<template>
  <TeacherShell title="个人空间">
    <div class="page-head"><div><div class="page-title">个人空间</div><div class="page-sub">教师账号信息与工作台入口</div></div></div>
    <div class="grid" style="grid-template-columns:300px 1fr;align-items:start">
      <div class="card"><div class="card-body" style="text-align:center;padding:34px 20px">
        <div class="big-avatar">张</div><h3 style="margin-top:14px;color:var(--ink)">{{ user.name }}</h3>
        <div class="tag tag-green" style="margin-top:8px">{{ user.role }}</div>
        <div class="hr"></div>
        <button class="btn" style="width:100%" @click="router.push('/teacher/index.html')">返回工作台</button>
      </div></div>
      <div class="card"><div class="card-head"><span class="card-title">基本信息</span></div><div class="card-body">
        <div class="grid g2" style="gap:14px">
          <div class="field"><label>姓名</label><input class="input" :value="user.name" disabled /></div>
          <div class="field"><label>账号</label><input class="input" :value="user.username" disabled /></div>
          <div class="field"><label>身份</label><input class="input" :value="user.role" disabled /></div>
          <div class="field"><label>登录时间</label><input class="input" :value="user.loginTime" disabled /></div>
        </div>
        <div class="card-head" style="border:1px solid var(--line);border-radius:10px;margin-top:20px;padding:12px 14px"><span class="card-title">授课班级</span></div>
        <div style="margin-top:10px"><div v-for="c in teacherStore.classes" :key="c.id" class="row" style="justify-content:space-between;padding:9px 0;border-bottom:1px solid var(--line)"><span>{{ c.name }}</span><span class="small muted">{{ c.students.length }} 名学生</span></div></div>
      </div></div>
    </div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore } from '@/stores/demoData'
const router = useRouter()
const user = teacherStore.currentUser
</script>

<style scoped>
.big-avatar { width: 84px; height: 84px; margin: 0 auto; border-radius: 50%; display: grid; place-items: center; font-size: 34px; font-weight: 700; color: #fff; background: linear-gradient(135deg, #5eead4, #3b82f6); }
.hr { height: 1px; background: var(--line); margin: 18px 0; }
@media (max-width: 900px) { .grid { grid-template-columns: 1fr !important; } }
</style>
