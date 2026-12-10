<template>
  <TeacherShell title="工作台">
    <div class="welcome">
      <div><h2>{{ greeting }}，{{ user.name }} 老师</h2><p>今天有 {{ todayRecords }} 条新测试记录，{{ unread }} 条未读公告。</p></div>
      <button class="btn btn-primary" @click="router.push('/teacher/question-bank.html')">进入题库试卷</button>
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
        <div class="card-head"><span class="card-title">班级概览</span><button class="btn btn-sm" @click="router.push('/teacher/classes.html')">管理班级</button></div>
        <div class="card-body">
          <div class="grid g2" style="gap:10px">
            <div class="mini"><div class="label">班级数</div><div class="num">{{ teacherStore.classes.length }}</div></div>
            <div class="mini"><div class="label">学生总数</div><div class="num">{{ totalStudents }}</div></div>
            <div class="mini"><div class="label">测试记录</div><div class="num">{{ teacherStore.records.length }}</div></div>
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
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore, fmtDate, type Notice } from '@/stores/demoData'

const router = useRouter()
const user = teacherStore.currentUser
const viewing = ref<Notice | null>(null)
const greeting = computed(() => { const h = new Date().getHours(); return h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好' })
const todayRecords = computed(() => teacherStore.records.filter((r) => Date.now() - r.ts < 7 * 86400000).length)
const totalStudents = computed(() => teacherStore.classes.reduce((s, c) => s + c.students.length, 0))
const avgAccuracy = computed(() => Math.round(teacherStore.records.reduce((s, r) => s + r.accuracy, 0) / Math.max(1, teacherStore.records.length)))
const weakPoints = ['顺序表与链表', 'TCP 与 UDP', '常见分布']
const entries = [
  { title: '班级学生', desc: '查看班级与学生学情', icon: '♙', bg: '#dbeafe', path: '/teacher/classes.html' },
  { title: '知识库', desc: '维护课程章节与资料', icon: '▣', bg: '#dcfce7', path: '/teacher/knowledge.html' },
  { title: '题库试卷', desc: '命制试卷并发布给学生', icon: '📝', bg: '#ede9fe', path: '/teacher/question-bank.html' },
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
