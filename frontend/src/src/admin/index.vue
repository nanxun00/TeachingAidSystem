<template>
  <AdminShell title="工作台">
    <div class="welcome">
      <div>
        <h2>{{ greeting }}，{{ user.nickname }}</h2>
        <p>今天是 {{ today }}，欢迎回到教学辅助系统管理后台。</p>
      </div>
      <button class="btn btn-primary" @click="router.push('/admin/analysis.html')">查看数据分析</button>
    </div>

    <div class="grid g4" style="margin-bottom:16px">
      <div v-for="s in stats" :key="s.label" class="card stat">
        <div class="label">{{ s.label }}</div>
        <div class="num" :style="{ color: s.color }">{{ s.value }}</div>
        <div class="trend" :style="{ color: s.color }">{{ s.trend }}</div>
      </div>
    </div>

    <div class="grid g2">
      <div class="card">
        <div class="card-head"><span class="card-title">我的项目</span><span class="small muted">近期维护</span></div>
        <div class="card-body">
          <div v-for="p in projects" :key="p.name" class="proj" @click="router.push(p.path)">
            <div class="proj-ico" :style="{ background: p.bg }">{{ p.icon }}</div>
            <div style="flex:1">
              <div class="strong">{{ p.name }}</div>
              <div class="small muted">{{ p.desc }}</div>
            </div>
            <span class="tag" :class="p.tagClass">{{ p.mod }}</span>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">最近修改</span><a class="small" @click="router.push('/admin/log.html')">查看全部 →</a></div>
        <div class="card-body">
          <div v-for="l in adminStore.opLogs.slice(0, 5)" :key="l.id" class="recent">
            <span class="dot" :style="{ background: l.status === '成功' ? '#16a34a' : '#dc2626' }"></span>
            <span class="strong">{{ l.user }}</span>
            <span>{{ l.content }}</span>
            <span class="spacer"></span>
            <span class="small muted">{{ fmtDate(l.ts) }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><span class="card-title">公告通知</span><a class="small" @click="router.push('/admin/notice.html')">管理公告 →</a></div>
      <div class="card-body notice-list">
        <div v-for="n in adminStore.notices.slice(0, 4)" :key="n.id" class="nrow">
          <span class="tag tag-blue">{{ n.type }}</span>
          <span class="strong">{{ n.title }}</span>
          <span class="spacer"></span>
          <span class="small muted">{{ fmtDate(n.publishTime) }}</span>
        </div>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, fmtDate } from '@/stores/demoData'

const router = useRouter()
const user = adminStore.currentUser
const today = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })
const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 6 ? '夜深了' : h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好'
})
const stats = computed(() => [
  { label: '用户总数', value: adminStore.users.length, trend: '↑ 较上月 +2', color: '#2563eb' },
  { label: '公告数量', value: adminStore.notices.length, trend: '本周新增 1 条', color: '#7c3aed' },
  { label: '今日登录', value: adminStore.loginLogs.length, trend: '正常运行', color: '#059669' },
  { label: '操作记录', value: adminStore.opLogs.length, trend: '全部成功', color: '#d97706' },
])
const projects = [
  { name: '用户与权限管理', desc: '维护账号、角色与数据权限', icon: '♙', bg: '#dbeafe', path: '/admin/user.html', mod: '常用', tagClass: 'tag-blue' },
  { name: '知识库与题库', desc: '检索三端资料与试题内容', icon: '▣', bg: '#ede9fe', path: '/admin/file.html', mod: '教学', tagClass: 'tag-purple' },
  { name: '通知公告', desc: '面向师生发布消息', icon: '✦', bg: '#dcfce7', path: '/admin/notice.html', mod: '消息', tagClass: 'tag-green' },
  { name: '系统配置与日志', desc: '监控运行状态与操作记录', icon: '⚙', bg: '#fef3c7', path: '/admin/config.html', mod: '系统', tagClass: 'tag-orange' },
]
</script>

<style scoped>
.welcome { display: flex; justify-content: space-between; align-items: center; padding: 20px 22px; margin-bottom: 16px; border-radius: 12px; color: #fff; background: linear-gradient(110deg, #1e40af, #4338ca); }
.welcome h2 { font-size: 20px; }
.welcome p { opacity: .82; font-size: 13px; margin-top: 4px; }
.proj { display: flex; align-items: center; gap: 12px; padding: 11px 0; border-bottom: 1px solid var(--line); cursor: pointer; }
.proj:last-child { border-bottom: none; }
.proj:hover .strong { color: var(--primary); }
.proj-ico { width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center; font-size: 18px; }
.recent { display: flex; align-items: center; gap: 8px; padding: 9px 0; border-bottom: 1px solid var(--line); font-size: 13px; }
.recent:last-child { border-bottom: none; }
.dot { width: 7px; height: 7px; border-radius: 50%; flex: none; }
.nrow { display: flex; align-items: center; gap: 10px; padding: 9px 0; border-bottom: 1px solid var(--line); }
.nrow:last-child { border-bottom: none; }
</style>
