<template>
  <AdminShell title="工作台">
    <div class="welcome">
      <div>
        <h2>{{ greeting }}，{{ user.nickname }}</h2>
        <p>今天是 {{ today }}，欢迎回到教学辅助系统管理后台。</p>
      </div>
      <button class="btn btn-primary" @click="router.push('/admin/analysis')">查看数据分析</button>
    </div>

    <div v-if="err" style="margin-bottom:16px;background:#b91c1c;color:#fff;padding:10px 16px;border-radius:8px">{{ err }}</div>

    <div class="grid g4" style="margin-bottom:16px">
      <div v-for="s in stats" :key="s.label" class="card stat">
        <div class="label">{{ s.label }}</div>
        <div class="num" :style="{ color: s.color }">{{ s.value }}</div>
        <div class="trend" :style="{ color: s.color }">{{ s.trend }}</div>
      </div>
    </div>

    <div class="grid g2">
      <div class="card">
        <div class="card-head"><span class="card-title">快捷入口</span><span class="small muted">页面导航</span></div>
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
        <div class="card-head"><span class="card-title">最近修改</span><a class="small" @click="router.push('/admin/log')">查看全部 →</a></div>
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
      <div class="card-head"><span class="card-title">公告通知</span><a class="small" @click="router.push('/admin/notice')">管理公告 →</a></div>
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
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, fmtDate } from '@/stores/demoData'
import { systemApi } from '@/api'

const router = useRouter()
const user = adminStore.currentUser
const today = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })
const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 6 ? '夜深了' : h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好'
})
const dashboard = ref<{ pv: number; ip: number; notices: number }>({ pv: 0, ip: 0, notices: 0 })
const err = ref('')
onMounted(async () => {
  try {
    const [pv, ip, notices] = await Promise.all([
      systemApi.dashboardPv(30), systemApi.dashboardIp(30), systemApi.dashboardNotice(),
    ])
    dashboard.value = {
      pv: Number((pv as any)?.total ?? 0),
      ip: Number((ip as any)?.total ?? 0),
      notices: (Array.isArray(notices) ? notices.length : 0) || adminStore.notices.length,
    }
  } catch (e: any) { err.value = `统计数据加载失败：${e?.message || '请检查后端接口'}` }
})
const stats = computed(() => [
  { label: '累计访问', value: dashboard.value.pv, trend: '后端访问日志', color: '#2563eb' },
  { label: '独立 IP', value: dashboard.value.ip, trend: '后端访问日志', color: '#7c3aed' },
  { label: '公告数量', value: dashboard.value.notices, trend: '后端公告接口', color: '#059669' },
])
const projects = [
  { name: '用户与权限管理', desc: '维护账号、角色与数据权限', icon: '♙', bg: '#dbeafe', path: '/admin/user', mod: '常用', tagClass: 'tag-blue' },
  { name: '知识库与题库', desc: '检索三端资料与试题内容', icon: '▣', bg: '#ede9fe', path: '/admin/file', mod: '教学', tagClass: 'tag-purple' },
  { name: '通知公告', desc: '面向师生发布消息', icon: '✦', bg: '#dcfce7', path: '/admin/notice', mod: '消息', tagClass: 'tag-green' },
  { name: '系统配置与日志', desc: '监控运行状态与操作记录', icon: '⚙', bg: '#fef3c7', path: '/admin/config', mod: '系统', tagClass: 'tag-orange' },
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
