<template>
  <AdminShell title="个人中心">
    <div class="page-head"><div><div class="page-title">个人中心</div><div class="page-sub">查看与维护个人资料及安全设置</div></div></div>
    <div class="grid" style="grid-template-columns:300px 1fr;align-items:start">
      <div class="card">
        <div class="card-body" style="text-align:center;padding:32px 20px">
          <div class="big-avatar">管</div>
          <h3 style="margin-top:14px;color:var(--ink)">{{ user.nickname }}</h3>
          <div class="tag tag-blue" style="margin-top:8px">{{ user.role }}</div>
          <div class="hr"></div>
          <div class="row" style="justify-content:space-between;padding:6px 0"><span class="muted">用户名</span><b>{{ user.username }}</b></div>
          <div class="row" style="justify-content:space-between;padding:6px 0"><span class="muted">手机</span><b>{{ mask(user.phone) }}</b></div>
          <div class="row" style="justify-content:space-between;padding:6px 0"><span class="muted">邮箱</span><b>{{ user.email }}</b></div>
          <button class="btn" style="margin-top:18px;width:100%" @click="toast('编辑昵称功能已开放')">编辑昵称</button>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">基本信息</span></div>
        <div class="card-body">
          <div class="form-grid">
            <div class="field"><label>用户名</label><input class="input" :value="user.username" disabled /></div>
            <div class="field"><label>昵称</label><input v-model="nickname" class="input" /></div>
            <div class="field"><label>手机号</label><input class="input" :value="user.phone" disabled /></div>
            <div class="field"><label>邮箱</label><input class="input" :value="user.email" disabled /></div>
            <div class="field"><label>部门</label><input class="input" :value="user.dept" disabled /></div>
            <div class="field"><label>角色</label><input class="input" :value="user.role" disabled /></div>
            <div class="field"><label>注册时间</label><input class="input" :value="user.createTime" disabled /></div>
          </div>
          <button class="btn btn-primary" style="margin-top:16px" @click="saveNickname">保存修改</button>
        </div>
        <div class="card-head" style="border-top:1px solid var(--line)"><span class="card-title">安全设置</span></div>
        <div class="card-body" style="padding-top:6px">
          <div v-for="s in securities" :key="s.title" class="security">
            <div class="sec-ico">{{ s.icon }}</div>
            <div style="flex:1"><div class="strong">{{ s.title }}</div><div class="small muted">{{ s.desc }}</div></div>
            <button class="btn btn-sm" @click="toast('已发送验证请求')">修改</button>
          </div>
        </div>
      </div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore } from '@/stores/demoData'

const user = adminStore.currentUser
const nickname = ref(user.nickname)
const tip = ref('')
const mask = (s: string) => s.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2')
const securities = [
  { title: '绑定手机', desc: '已绑定 ' + mask(user.phone), icon: '📱' },
  { title: '绑定邮箱', desc: '已绑定 ' + user.email, icon: '✉' },
  { title: '登录密码', desc: '上次修改于 30 天前', icon: '🔒' },
]
const saveNickname = () => { user.nickname = nickname.value; toast('昵称已保存') }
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
