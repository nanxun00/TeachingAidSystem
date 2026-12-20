<template>
  <TeacherShell title="工作台">
    <section class="hero">
      <div class="hero-main">
        <span class="hero-tag">教学辅助系统 · 教师工作台</span>
        <h1>{{ greeting }}，{{ user.name || '老师' }}</h1>
        <p class="hero-desc">面向班级管理、知识库建设、智能组卷与学情分析的一体化教学平台，帮您更清楚地掌握每个班级的学习情况。</p>
        <div class="hero-actions">
          <button class="hero-btn primary" @click="router.push('/teacher/profile')"><SvgIcon name="user" :size="15" />进入个人中心</button>
          <button class="hero-btn ghost" @click="router.push('/teacher/classes')"><SvgIcon name="classes" :size="15" />查看班级学生</button>
        </div>
      </div>
      <aside class="hero-panel">
        <div class="hp-head"><span>系统状态</span><span class="hp-badge">运行中</span></div>
        <div class="hp-clock">{{ clock }}</div>
        <div class="hp-ver">版本 v{{ version }}</div>
        <div class="hp-stats">
          <div class="hp-stat"><span>班级数</span><b>{{ workbench.classCount }}</b></div>
          <div class="hp-stat"><span>测试记录</span><b>{{ todayRecords }}</b></div>
        </div>
      </aside>
    </section>

    <div class="grid g2">
      <div class="card">
        <div class="card-head"><span class="card-title">班级概览</span><button class="btn btn-sm" @click="router.push('/teacher/classes')">管理班级</button></div>
        <div class="card-body">
          <div class="grid g2" style="gap:10px">
            <div class="mini"><div class="label">班级数</div><div class="num">{{ workbench.classCount }}</div></div>
            <div class="mini"><div class="label">学生总数</div><div class="num">{{ totalStudents }}</div></div>
            <div class="mini"><div class="label">测试记录</div><div class="num">{{ todayRecords }}</div></div>
            <div class="mini"><div class="label">平均正确率</div><div class="num">{{ avgAccuracy }}%</div></div>
          </div>
          <div class="small muted" style="margin-top:14px">薄弱知识点：<span v-for="p in weakPoints" :key="p" class="tag tag-orange" style="margin-right:6px">{{ p }}</span></div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">通知公告</span></div>
        <div class="card-body">
          <template v-if="teacherStore.notices.length">
            <div v-for="n in teacherStore.notices.slice(0,4)" :key="n.id" class="nrow" @click="viewing=n">
              <span class="tag tag-blue">{{ n.type }}</span><span class="strong">{{ n.title }}</span><span class="spacer"></span><span class="small muted">{{ fmtDate(n.publishTime) }}</span>
            </div>
          </template>
          <div v-else class="empty-state">
            <svg viewBox="0 0 96 96" fill="none"><rect x="18" y="24" width="60" height="48" rx="8" fill="#f5f3ff" stroke="#ddd6fe" stroke-width="2"/><path d="M18 36h60" stroke="#ddd6fe" stroke-width="2"/><path d="M30 50h36M30 60h24" stroke="#c4b5fd" stroke-width="3" stroke-linecap="round"/><circle cx="66" cy="66" r="12" fill="#ede9fe"/><path d="M61 66h10M66 61v10" stroke="#7c3aed" stroke-width="2" stroke-linecap="round"/></svg>
            <div class="es-title">暂无最新通知</div>
            <div class="es-desc">公告发布后将在此展示标题与时间</div>
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:18px">
      <div class="card-head"><span class="card-title">最近测试记录</span><span class="small muted">来自已发布试卷</span></div>
      <div v-if="teacherStore.records.length" class="table-wrap"><table><thead><tr><th>学生</th><th>试卷</th><th>得分</th><th>正确率</th><th>用时</th><th>时间</th></tr></thead><tbody>
        <tr v-for="r in teacherStore.records.slice(0,6)" :key="r.id"><td>{{ r.studentName }}</td><td>{{ r.paperName }}</td><td><b>{{ r.score }}</b> / {{ r.total }}</td><td><span class="tag" :class="r.accuracy>=80?'tag-green':'tag-orange'">{{ r.accuracy }}%</span></td><td>{{ r.duration }} 分钟</td><td>{{ fmtDate(r.ts) }}</td></tr>
      </tbody></table></div>
      <div v-else class="empty-state">
        <svg viewBox="0 0 96 96" fill="none"><rect x="20" y="18" width="56" height="64" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="2"/><path d="M32 34h32M32 46h32M32 58h20" stroke="#cbd5e1" stroke-width="3" stroke-linecap="round"/><circle cx="64" cy="64" r="16" fill="#f5f3ff" stroke="#c4b5fd" stroke-width="2"/><path d="m58 64 4 4 8-9" stroke="#7c3aed" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <div class="es-title">暂无测试记录</div>
        <div class="es-desc">学生交卷后将在此展示</div>
      </div>
    </div>

    <div v-if="viewing" class="modal-mask" @click.self="viewing=null"><div class="modal"><div class="modal-head"><span>{{ viewing.title }}</span><span class="x" @click="viewing=null">×</span></div><div class="modal-body"><p>{{ viewing.content }}</p></div><div class="modal-foot"><button class="btn" @click="viewing=null">关闭</button></div></div></div>
    <div v-if="err" class="notice notice-warn" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);z-index:200;box-shadow:var(--shadow-lg);max-width:520px">部分数据加载失败：{{ err }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import TeacherShell from '@/components/TeacherShell.vue'
import SvgIcon from '@/components/SvgIcon.vue'
import { teacherStore, fmtDate, type Notice } from '@/stores/demoData'
import { eduApi } from '@/api'
import pkg from '../../package.json'

const router = useRouter()
const user = teacherStore.currentUser
const viewing = ref<Notice | null>(null)
const err = ref('')
const version = pkg.version

// 实时时钟：每秒刷新，显示到秒
const clock = ref('')
const tick = () => {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  clock.value = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}
let clockTimer: number | undefined
onUnmounted(() => { if (clockTimer) window.clearInterval(clockTimer) })
const workbench = ref<{ classCount: number; studentCount: number; testCount: number; avgScore: number; weakPoints: string[] }>({ classCount: 0, studentCount: 0, testCount: 0, avgScore: 0, weakPoints: [] })
onMounted(async () => {
  const failed = (label: string, e: any) => {
    const msg = e?.message || '接口异常'
    err.value = err.value ? `${err.value}；${label}：${msg}` : `${label}：${msg}`
  }
  const [wb, notices] = await Promise.all([
    eduApi.workbenchStats().catch((e) => { failed('班级统计', e); return null }),
    eduApi.listNotices('teacher').catch((e) => { failed('通知公告', e); return null }),
  ])
  if (wb) {
    const classes: any[] = (wb as any)?.classes || []
    const weakSet = new Set<string>()
    classes.forEach((c) => {
      const wp = c.weakPoints
      if (Array.isArray(wp)) wp.forEach((w: any) => { const n = w?.name || w; if (n) weakSet.add(String(n)) })
      else if (typeof wp === 'string' && wp.trim()) wp.split(/[,，、]/).forEach((n) => { if (n.trim()) weakSet.add(n.trim()) })
    })
    workbench.value = {
      classCount: classes.length,
      studentCount: classes.reduce((s, c) => s + Number(c.studentCount || 0), 0),
      testCount: classes.reduce((s, c) => s + Number(c.testCount || 0), 0),
      avgScore: classes.length ? Math.round(classes.reduce((s, c) => s + Number(c.avgScore || 0), 0) / classes.length) : 0,
      weakPoints: [...weakSet].slice(0, 6),
    }
  }
  if (Array.isArray(notices) && notices.length) teacherStore.notices = notices as any
  tick()
  clockTimer = window.setInterval(tick, 1000)
})
const greeting = computed(() => { const h = new Date().getHours(); return h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好' })
const unread = computed(() => teacherStore.notices.length)
const todayRecords = computed(() => workbench.value.testCount)
const totalStudents = computed(() => workbench.value.studentCount)
const avgAccuracy = computed(() => workbench.value.avgScore)
const weakPoints = computed(() => workbench.value.weakPoints.length ? workbench.value.weakPoints : ['暂无薄弱点数据'])
</script>

<style scoped>
/* 顶部欢迎横幅：紫色渐变，对齐侧栏主色 */
.hero {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 22px;
  padding: 26px 28px;
  margin-bottom: 20px;
  border-radius: 16px;
  background: linear-gradient(115deg, #6d28d9 0%, #7c3aed 52%, #8b5cf6 100%);
  color: #fff;
  overflow: hidden;
  position: relative;
}
.hero::before {
  content: '';
  position: absolute;
  inset: 0;
  background: url('/login-campus.jpg') center 45% / cover no-repeat;
  opacity: .1;
  filter: grayscale(1);
  pointer-events: none;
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
/* 右侧状态卡：半透明 REAL 数据，不用编造的状态话术 */
.hero-panel {
  position: relative;
  z-index: 1;
  flex: 0 0 300px;
  align-self: stretch;
  padding: 16px 18px;
  border-radius: 13px;
  background: rgba(255,255,255,.16);
  border: 1px solid rgba(255,255,255,.3);
  backdrop-filter: blur(4px);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.hp-head { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 600; }
.hp-badge { padding: 3px 10px; border-radius: 20px; background: rgba(255,255,255,.22); border: 1px solid rgba(255,255,255,.35); font-size: 11px; font-weight: 500; }
.hp-clock { font-size: 22px; font-weight: 700; letter-spacing: .5px; margin-top: 12px; font-variant-numeric: tabular-nums; }
.hp-ver { font-size: 11px; color: rgba(255,255,255,.78); margin-top: 4px; }
.hp-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 14px; }
.hp-stat { padding: 10px 12px; border-radius: 9px; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.22); }
.hp-stat span { display: block; font-size: 11px; color: rgba(255,255,255,.82); }
.hp-stat b { display: block; font-size: 20px; font-weight: 700; margin-top: 3px; }
.mini { background: var(--gray-50); border-radius: var(--r-sm); padding: 12px; }
.mini .label { font-size: 12px; color: var(--ink-3); } .mini .num { font-size: 22px; font-weight: 700; color: var(--ink); }
.nrow { display: flex; align-items: center; gap: 8px; padding: 9px 0; border-bottom: 1px solid var(--line); cursor: pointer; } .nrow:last-child { border-bottom: none; }
@media (max-width: 680px) {
  .hero { flex-direction: column; padding: 20px 18px; }
  .hero-main h1 { font-size: 21px; }
  .hero-panel { flex: 1 1 auto; width: 100%; }
}
</style>

<style scoped src="@/styles/teacher/index.css"></style>
