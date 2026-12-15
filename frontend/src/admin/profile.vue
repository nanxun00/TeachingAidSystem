<template>
  <AdminShell title="个人中心">
    <div class="page-head"><div><div class="page-title">个人中心</div><div class="page-sub">查看与维护账号与邮箱</div></div></div>
    <div class="grid" style="grid-template-columns:300px 1fr;align-items:start">
      <div class="card">
        <div class="card-body" style="text-align:center;padding:32px 20px">
          <div class="big-avatar">管</div>
          <h3 style="margin-top:14px;color:var(--ink)">{{ user.username }}</h3>
          <div class="hr"></div>
          <div class="row" style="justify-content:space-between;padding:6px 0"><span class="muted">用户名</span><b>{{ user.username }}</b></div>
          <div class="row" style="justify-content:space-between;padding:6px 0"><span class="muted">邮箱</span><b>{{ user.email }}</b></div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">基本信息</span></div>
        <div class="card-body">
          <div class="form-grid">
            <div class="field"><label>用户名</label><input class="input" :value="user.username" disabled /></div>
            <div class="field"><label>邮箱</label><input v-model="email" class="input" :placeholder="user.email ? `当前：${user.email}（留空不修改）` : '邮箱'" /></div>
          </div>
          <button class="btn btn-primary" style="margin-top:16px" @click="save">保存修改</button>
        </div>
      </div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
    <div v-if="err" class="toast" style="background:#b91c1c">{{ err }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore } from '@/stores/demoData'
import { systemApi } from '@/api'

const user = adminStore.currentUser
const email = ref('')
let nickname = user.nickname || ''
let gender = 1
const tip = ref('')
const err = ref('')
onMounted(async () => {
  try {
    const p: any = await systemApi.adminProfile()
    if (p) {
      user.username = p.username || ''
      user.email = p.email || ''
      nickname = p.nickname || p.name || nickname
      gender = Number(p.gender) || 1
    }
  } catch (e: any) { err.value = e?.message || '加载个人资料失败' }
})
const save = async () => {
  err.value = ''
  try {
    if (!email.value.trim()) return toast('请输入新邮箱')
    const newEmail = email.value.trim()
    const body: any = { nickname, gender, email: newEmail }
    await systemApi.updateAdminProfile(body)
    user.email = newEmail
    email.value = ''
    toast('邮箱已保存')
  } catch (e: any) { err.value = e?.message || '保存失败' }
}
const toast = (msg: string) => { tip.value = msg; window.setTimeout(() => { tip.value = '' }, 2200) }
</script>

<style scoped>
.big-avatar { width: 84px; height: 84px; margin: 0 auto; border-radius: 50%; display: grid; place-items: center; font-size: 34px; font-weight: 700; color: #fff; background: linear-gradient(135deg, #60a5fa, #a78bfa); }
.hr { height: 1px; background: var(--line); margin: 16px 0; }
.security { display: flex; align-items: center; gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--line); }
.security:last-child { border-bottom: none; }
.sec-ico { width: 36px; height: 36px; border-radius: 9px; background: #eff6ff; display: grid; place-items: center; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .grid { grid-template-columns: 1fr !important; } }
</style>
