<template>
  <TeacherShell title="个人空间">
    <div class="page-head"><div><div class="page-title">个人空间</div><div class="page-sub">教师账号信息与工作台入口</div></div></div>
    <div class="grid" style="grid-template-columns:300px 1fr;align-items:start">
      <div class="card"><div class="card-body" style="text-align:center;padding:34px 20px">
        <div class="big-avatar">{{ (user.name || '师').slice(0,1) }}</div><h3 style="margin-top:14px;color:var(--ink)">{{ user.name || '—' }}</h3>
        <div class="tag tag-green" style="margin-top:8px">{{ user.role || '教师' }}</div>
        <div class="hr"></div>
        <button class="btn" style="width:100%;margin-bottom:8px" @click="router.push('/teacher/index')">返回工作台</button>
        <button class="btn" style="width:100%" @click="logout">退出登录</button>
      </div></div>
      <div class="card"><div class="card-head"><span class="card-title">基本信息</span></div><div class="card-body">
        <div class="grid g2" style="gap:14px">
          <div class="field"><label>姓名</label><input v-model="form.name" class="input" placeholder="请填写姓名" /></div>
          <div class="field"><label>性别</label><select v-model.number="form.gender" class="select"><option :value="1">男</option><option :value="2">女</option></select></div>
          <div class="field"><label>账号</label><input class="input" :value="user.username" disabled /></div>
          <div class="field"><label>身份</label><input class="input" :value="user.role" disabled /></div>
          <div class="field"><label>登录时间</label><input class="input" :value="user.loginTime" disabled /></div>
        </div>
        <button class="btn btn-primary" style="margin-top:14px" @click="save">保存资料</button>
        <div class="card-head" style="border:1px solid var(--line);border-radius:10px;margin-top:20px;padding:12px 14px"><span class="card-title">授课班级</span></div>
        <div style="margin-top:10px"><div v-for="c in teacherStore.classes" :key="c.id" class="row" style="justify-content:space-between;padding:9px 0;border-bottom:1px solid var(--line)"><span>{{ c.name }}</span><span class="small muted">{{ c.students.length }} 名学生</span></div></div>
      </div></div>
    </div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'
const router = useRouter()
const user = teacherStore.currentUser as any
const err = ref('')
const form = reactive({ name: user.name || '', gender: Number(user.gender) || 1 })
onMounted(async () => {
  try {
    await connectBackend()
    const p: any = await eduApi.eduProfile()
    if (p) {
      user.name = p.name || user.name
      user.username = p.username || user.username
      user.gender = p.gender || 1
      form.name = p.name || form.name
      form.gender = Number(p.gender) || 1
      user.role = '教师'
      user.loginTime = user.loginTime || new Date().toLocaleString()
    }
  } catch (e: any) { err.value = e?.message || '加载个人信息失败' }
})
const save = async () => {
  err.value = ''
  try {
    const res: any = await eduApi.updateEduProfile({ name: form.name, gender: form.gender })
    user.name = res?.name ?? form.name
    user.gender = form.gender
  } catch (e: any) { err.value = e?.message || '保存失败' }
}
const logout = () => { eduApi.teacherLogout(); router.push('/teacher/login') }
</script>

<style scoped>
.big-avatar { width: 84px; height: 84px; margin: 0 auto; border-radius: 50%; display: grid; place-items: center; font-size: 34px; font-weight: 700; color: #fff; background: linear-gradient(135deg, #5eead4, #3b82f6); }
.hr { height: 1px; background: var(--line); margin: 18px 0; }
@media (max-width: 900px) { .grid { grid-template-columns: 1fr !important; } }
</style>

<style scoped src="@/styles/teacher/profile.css"></style>
