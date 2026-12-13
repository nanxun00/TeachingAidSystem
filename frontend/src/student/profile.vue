<template>
  <StudentShell title="个人空间">
  <div class="page-root">
    <div class="wrap">
      <div class="page-head">
        <div><div class="page-title">个人空间</div><div class="page-sub">查看个人信息与学习概览</div></div>
        <button class="btn" @click="logout">退出登录</button>
      </div>

      <div class="profile-layout">
        <div class="card profile-card">
          <div class="av">{{ user.name.slice(0, 1) }}</div>
          <h1>{{ user.name }}</h1>
          <div class="sub">{{ user.email }}</div>
          <span class="tag tag-blue">学生</span>
          <div class="hr"></div>
          <div class="kv"><span>登录时间</span><b>{{ user.loginTime }}</b></div>
        </div>

        <div class="main-col">
          <div class="card">
            <h2>基本信息</h2>
            <div class="info-grid">
              <div class="row"><div class="l">姓名</div><div class="v"><input v-model="form.name" class="input" placeholder="请填写姓名" /></div></div>
              <div class="row"><div class="l">邮箱</div><div class="v">{{ user.email }}</div></div>
              <div class="row"><div class="l">性别</div><div class="v"><select v-model.number="form.gender" class="select"><option :value="1">男</option><option :value="2">女</option></select></div></div>
              <div class="row"><div class="l">身份</div><div class="v">学生</div></div>
            </div>
            <button class="btn btn-primary" style="margin-top:14px" @click="save">保存资料</button>
          </div>
          <div class="card">
            <h2>学习概览</h2>
            <div class="stats">
              <div class="stat"><b>{{ records.length }}</b><span>累计测试</span></div>
              <div class="stat"><b>{{ avgAccuracy }}%</b><span>平均正确率</span></div>
              <div class="stat"><b>{{ questionCount }}</b><span>已完成题目</span></div>
            </div>
          </div>
        </div>
      </div>
      <div v-if="tip" class="toast">{{ tip }}</div>
      <div v-if="err" class="toast" style="background:#b91c1c">{{ err }}</div>
    </div>
  </div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore } from '@/stores/demoData'
import { eduApi, clearToken } from '@/api'

const router = useRouter()
const user = studentStore.currentUser as any
const records = studentStore.records
const form = reactive({ name: user.name || '', gender: Number(user.gender) || 1 })
const tip = ref('')
const err = ref('')
const avgAccuracy = computed(() => records.length ? Math.round(records.reduce((s, r) => s + r.accuracy, 0) / records.length) : 0)
const questionCount = computed(() => records.reduce((s, r) => s + (r.items?.length ?? 0), 0))
onMounted(async () => {
  try {
    const p: any = await eduApi.eduProfile()
    if (p) {
      user.name = p.name || user.name
      user.gender = p.gender || 1
      form.name = p.name || form.name
      form.gender = Number(p.gender) || 1
    }
  } catch (e: any) { err.value = e?.message || '加载个人资料失败' }
})
const save = async () => {
  err.value = ''; tip.value = ''
  try {
    const res: any = await eduApi.updateEduProfile({ name: form.name, gender: form.gender })
    user.name = res?.name ?? form.name
    user.gender = form.gender
    tip.value = '资料已保存'
  } catch (e: any) { err.value = e?.message || '保存失败' }
}
const logout = async () => {
  try { await eduApi.studentLogout() } catch { /* 忽略退出接口错误 */ }
  clearToken()
  router.push('/student/index')
}
</script>

<style scoped src="@/styles/student/profile.css"></style>
