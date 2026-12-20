<template>
  <AdminShell title="工作台">
    <section class="hero">
      <div class="hero-main">
        <span class="hero-tag">教学辅助系统 · 管理后台</span>
        <h1>{{ greeting }}，{{ displayName }}</h1>
        <p class="hero-desc">面向系统运维与教学数据管理的一体化后台，集中查看访问情况、公告通知与后台操作记录。</p>
        <div class="hero-actions">
          <button class="hero-btn primary" @click="router.push('/admin/profile')"><SvgIcon name="user" :size="15" />进入个人中心</button>
          <button class="hero-btn ghost" @click="router.push('/admin/log')"><SvgIcon name="doc" :size="15" />查看访问日志</button>
        </div>
      </div>
      <aside class="hero-panel">
        <div class="hp-head"><span>系统状态</span><span class="hp-badge">运行中</span></div>
        <div class="hp-clock">{{ clock }}</div>
        <div class="hp-ver">版本 v{{ version }}</div>
        <div class="hp-stats">
          <div class="hp-stat"><span>累计访问</span><b>{{ dashboard.pv }}</b></div>
          <div class="hp-stat"><span>独立 IP</span><b>{{ dashboard.ip }}</b></div>
          <div class="hp-stat"><span>公告数量</span><b>{{ dashboard.notices }}</b></div>
        </div>
      </aside>
    </section>

    <div v-if="err" class="notice notice-warn" style="margin-bottom:16px">统计数据加载失败：{{ err }} <a @click="retry">重试</a></div>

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

    <div class="card" style="margin-top:16px">
      <div class="card-head"><span class="card-title">公告通知</span><a class="small" @click="router.push('/admin/notice')">管理公告 →</a></div>
      <div class="card-body notice-list">
        <template v-if="adminStore.notices.length">
          <div v-for="n in adminStore.notices.slice(0, 4)" :key="n.id" class="nrow">
            <span class="tag tag-blue">{{ n.type }}</span>
            <span class="strong">{{ n.title }}</span>
            <span class="spacer"></span>
            <span class="small muted">{{ fmtDate(n.publishTime) }}</span>
          </div>
        </template>
        <div v-else class="empty-state">
          <svg viewBox="0 0 96 96" fill="none"><rect x="18" y="24" width="60" height="48" rx="8" fill="#f5f3ff" stroke="#ddd6fe" stroke-width="2"/><path d="M18 36h60" stroke="#ddd6fe" stroke-width="2"/><path d="M30 50h36M30 60h24" stroke="#c4b5fd" stroke-width="3" stroke-linecap="round"/><circle cx="66" cy="66" r="12" fill="#ede9fe"/><path d="M61 66h10M66 61v10" stroke="#7c3aed" stroke-width="2" stroke-linecap="round"/></svg>
          <div class="es-title">暂无最新通知</div>
          <div class="es-desc">公告发布后将在此展示标题与时间</div>
        </div>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AdminShell from '@/components/AdminShell.vue'
import SvgIcon from '@/components/SvgIcon.vue'
import { adminStore, fmtDate } from '@/stores/demoData'
import { systemApi } from '@/api'
import pkg from '../../package.json'

const router = useRouter()
const user = adminStore.currentUser
const version = pkg.version
const clock = ref('')
const tick = () => {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  clock.value = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}
let clockTimer: number | undefined
onUnmounted(() => { if (clockTimer) window.clearInterval(clockTimer) })
const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 6 ? '夜深了' : h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好'
})
// 管理端姓名：登录链路未写入 store，这里用个人中心同一接口补取真实昵称；
// 接口未返回时退回登录用户名，再兜底为"管理员"，避免横幅标题出现空白
const displayName = computed(() => user.nickname || user.username || '管理员')
const loadProfile = async () => {
  try {
    const p: any = await systemApi.adminProfile()
    if (p) {
      user.username = p.username || p.userName || user.username
      user.nickname = p.nickname || p.name || user.nickname
      user.email = p.email || user.email
    }
  } catch { /* 个人资料不可用时用兜底名称，不影响首页其它数据 */ }
}
const dashboard = ref<{ pv: number; ip: number; notices: number }>({ pv: 0, ip: 0, notices: 0 })
const err = ref('')
const loading = ref(true)
const loadDashboard = async () => {
  loading.value = true
  err.value = ''
  try {
    const [pv, ip, notices] = await Promise.all([
      systemApi.dashboardPv(30), systemApi.dashboardIp(30), systemApi.dashboardNotice(),
    ])
    dashboard.value = {
      pv: Number((pv as any)?.total ?? 0),
      ip: Number((ip as any)?.total ?? 0),
      notices: (Array.isArray(notices) ? notices.length : 0) || adminStore.notices.length,
    }
  } catch (e: any) { err.value = e?.message || '请检查后端接口' }
  finally { loading.value = false }
}
const retry = () => { void loadDashboard() }
onMounted(() => {
  void loadProfile()
  void loadDashboard()
  tick()
  clockTimer = window.setInterval(tick, 1000)
})
</script>

<style scoped>
/* 顶部欢迎横幅：紫色渐变，与教师端首页同一套样式 */
.hero {
  display: flex; align-items: stretch; justify-content: space-between; gap: 22px;
  padding: 26px 28px; margin-bottom: 18px; border-radius: 16px;
  background: linear-gradient(115deg, #6d28d9 0%, #7c3aed 52%, #8b5cf6 100%);
  color: #fff; overflow: hidden; position: relative;
}
.hero::before {
  content: ''; position: absolute; inset: 0;
  background: url('/login-campus.jpg') center 45% / cover no-repeat;
  opacity: .1; filter: grayscale(1); pointer-events: none;
}
.hero-main { position: relative; z-index: 1; max-width: 640px; }
.hero-tag { display: inline-block; padding: 4px 12px; border-radius: 20px; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.3); font-size: 11.5px; letter-spacing: .02em; }
.hero-main h1 { font-size: 26px; font-weight: 700; margin: 12px 0 8px; line-height: 1.25; }
.hero-desc { font-size: 13px; line-height: 1.7; color: rgba(255,255,255,.9); }
.hero-actions { display: flex; gap: 10px; margin-top: 18px; flex-wrap: wrap; }
.hero-btn { display: inline-flex; align-items: center; gap: 7px; height: 36px; padding: 0 16px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer; transition: transform .15s, background .15s; }
.hero-btn:hover { transform: translateY(-1px); }
.hero-btn.primary { background: #fff; color: #6d28d9; border: 1px solid #fff; }
.hero-btn.primary:hover { background: #f5f3ff; }
.hero-btn.ghost { background: rgba(255,255,255,.12); color: #fff; border: 1px solid rgba(255,255,255,.45); }
.hero-btn.ghost:hover { background: rgba(255,255,255,.22); }
.hero-panel {
  position: relative; z-index: 1; flex: 0 0 320px; align-self: stretch;
  padding: 16px 18px; border-radius: 13px;
  background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.3);
  backdrop-filter: blur(4px); display: flex; flex-direction: column; justify-content: space-between;
}
.hp-head { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 600; }
.hp-badge { padding: 3px 10px; border-radius: 20px; background: rgba(255,255,255,.22); border: 1px solid rgba(255,255,255,.35); font-size: 11px; font-weight: 500; }
.hp-clock { font-size: 22px; font-weight: 700; letter-spacing: .5px; margin-top: 12px; font-variant-numeric: tabular-nums; }
.hp-ver { font-size: 11px; color: rgba(255,255,255,.78); margin-top: 4px; }
.hp-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 14px; }
.hp-stat { padding: 10px 10px; border-radius: 9px; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.22); }
.hp-stat span { display: block; font-size: 11px; color: rgba(255,255,255,.82); white-space: nowrap; }
.hp-stat b { display: block; font-size: 19px; font-weight: 700; margin-top: 3px; }
@media (max-width: 680px) {
  .hero { flex-direction: column; padding: 20px 18px; }
  .hero-main h1 { font-size: 21px; }
  .hero-panel { flex: 1 1 auto; width: 100%; }
}
.recent { display: flex; align-items: center; gap: 8px; padding: 9px 0; border-bottom: 1px solid var(--line); font-size: 13px; }
.recent:last-child { border-bottom: none; }
.dot { width: 7px; height: 7px; border-radius: 50%; flex: none; }
.nrow { display: flex; align-items: center; gap: 10px; padding: 9px 0; border-bottom: 1px solid var(--line); }
.nrow:last-child { border-bottom: none; }
</style>
