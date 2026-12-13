<template>
  <TeacherShell title="工作台">
    <div class="welcome">
      <div><h2>{{ greeting }}，{{ user.name }} 老师</h2><p>今天有 {{ todayRecords }} 条新测试记录，{{ unread }} 条未读公告。</p></div>
      <button class="btn btn-primary" @click="router.push('/teacher/question-bank')">进入题库试卷</button>
    </div>

    <h3 class="sec-title">快速入口</h3>
    <div class="grid g3">
      <div v-for="e in entries" :key="e.path" class="card entry" @click="router.push(e.path)">
        <div class="entry-ico" :style="{ background: e.bg }">{{ e.icon }}</div>
        <div><div class="strong">{{ e.title }}</div><div class="small muted">{{ e.desc }}</div></div>
        <span>→</span>
      </div>
    </div>

    <div class="grid g2" style="margin-top:18px">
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
          <div v-for="n in teacherStore.notices.slice(0,4)" :key="n.id" class="nrow" @click="viewing=n">
            <span class="tag tag-blue">{{ n.type }}</span><span class="strong">{{ n.title }}</span><span class="spacer"></span><span class="small muted">{{ fmtDate(n.publishTime) }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:18px">
      <div class="card-head"><span class="card-title">最近测试记录</span><span class="small muted">来自已发布试卷</span></div>
      <div class="table-wrap"><table><thead><tr><th>学生</th><th>试卷</th><th>得分</th><th>正确率</th><th>用时</th><th>时间</th></tr></thead><tbody>
        <tr v-for="r in teacherStore.records.slice(0,6)" :key="r.id"><td>{{ r.studentName }}</td><td>{{ r.paperName }}</td><td><b>{{ r.score }}</b> / {{ r.total }}</td><td><span class="tag" :class="r.accuracy>=80?'tag-green':'tag-orange'">{{ r.accuracy }}%</span></td><td>{{ r.duration }} 分钟</td><td>{{ fmtDate(r.ts) }}</td></tr>
      </tbody></table></div>
    </div>

    <div v-if="viewing" class="modal-mask" @click.self="viewing=null"><div class="modal"><div class="modal-head"><span>{{ viewing.title }}</span><span class="x" @click="viewing=null">×</span></div><div class="modal-body"><p>{{ viewing.content }}</p></div><div class="modal-foot"><button class="btn" @click="viewing=null">关闭</button></div></div></div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore, fmtDate, type Notice } from '@/stores/demoData'
import { eduApi } from '@/api'

const router = useRouter()
const user = teacherStore.currentUser
const viewing = ref<Notice | null>(null)
const err = ref('')
const workbench = ref<{ classCount: number; studentCount: number; testCount: number; avgScore: number; weakPoints: string[] }>({ classCount: 0, studentCount: 0, testCount: 0, avgScore: 0, weakPoints: [] })
onMounted(async () => {
  const failed = (label: string, e: any) => {
    const msg = e?.message || '接口异常'
    err.value = err.value ? `${err.value}；${label}：${msg}` : `${label}：${msg}`
  }
  const [wb, notices, records] = await Promise.all([
    eduApi.workbenchStats().catch((e) => { failed('班级统计', e); return null }),
    eduApi.listNotices('teacher').catch((e) => { failed('通知公告', e); return null }),
    eduApi.listRecords({ size: 100 }).catch((e) => { failed('最近测试', e); return null }),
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
  if (records) {
    const rec: any = records
    const list = Array.isArray(rec) ? rec : (rec?.list || [])
    teacherStore.records = list.map((r: any) => {
      let items: any = r.items || []
      if (typeof items === 'string') { try { items = JSON.parse(items || '[]') } catch { items = [] } }
      return {
        ...r,
        studentName: r.student_name ?? r.studentName ?? '',
        paperName: r.paper_name ?? r.paperName ?? '',
        ts: Number(r.ts ?? r.create_time ?? 0),
        items,
      }
    })
  }
})
const greeting = computed(() => { const h = new Date().getHours(); return h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好' })
const unread = computed(() => teacherStore.notices.length)
const todayRecords = computed(() => workbench.value.testCount)
const totalStudents = computed(() => workbench.value.studentCount)
const avgAccuracy = computed(() => workbench.value.avgScore)
const weakPoints = computed(() => workbench.value.weakPoints.length ? workbench.value.weakPoints : ['暂无薄弱点数据'])
const entries = [
  { title: '班级学生', desc: '查看班级与学生学情', icon: '♙', bg: '#dbeafe', path: '/teacher/classes' },
  { title: '知识库', desc: '维护课程章节与资料', icon: '▣', bg: '#dcfce7', path: '/teacher/knowledge' },
  { title: '题库试卷', desc: '命制试卷并同步到本班学生', icon: '📝', bg: '#ede9fe', path: '/teacher/question-bank' },
]
</script>

<style scoped>
.welcome { display: flex; justify-content: space-between; align-items: center; padding: 20px 22px; margin-bottom: 18px; border-radius: 12px; color: #fff; background: linear-gradient(110deg, #0f766e, #1d4ed8); }
.welcome h2 { font-size: 20px; } .welcome p { opacity: .82; font-size: 13px; margin-top: 4px; }
.sec-title { font-size: 15px; color: var(--ink); margin-bottom: 10px; }
.entry { display: flex; align-items: center; gap: 12px; padding: 16px; cursor: pointer; }
.entry:hover { border-color: #93c5fd; transform: translateY(-1px); }
.entry-ico { width: 44px; height: 44px; border-radius: 11px; display: grid; place-items: center; font-size: 20px; }
.mini { background: #f8fafc; border-radius: 10px; padding: 12px; }
.mini .label { font-size: 12px; color: var(--ink-3); } .mini .num { font-size: 22px; font-weight: 700; color: var(--ink); }
.nrow { display: flex; align-items: center; gap: 8px; padding: 9px 0; border-bottom: 1px solid var(--line); cursor: pointer; } .nrow:last-child { border-bottom: none; }
</style>

<style scoped src="@/styles/teacher/index.css"></style>
