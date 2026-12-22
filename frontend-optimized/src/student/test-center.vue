<template>
  <StudentShell title="测试中心">
  <div class="page-root">
    <main class="main">
      <div class="page-head">
        <h1>测试中心</h1>
        <div class="sub">选择一套试卷开始测试，系统自动阅卷并记录答题正误与耗时，用于分析知识薄弱点。</div>
      </div>

      <div id="statCards" class="stat-cards">
        <div v-for="s in stats" :key="s.label" class="stat-card"><div class="num">{{ s.value }}</div><div class="lbl">{{ s.label }}</div></div>
      </div>

      <div class="section">
        <h2>选择试卷 <span class="badge">来自智能组卷保存的试卷</span></h2>
        <div id="paperGrid" class="paper-grid">
          <div v-for="p in studentStore.papers" :key="p.id" class="pcard">
            <div class="pt"><span class="pic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><path d="M14 2v6h6" /></svg></span><div><div class="pname">{{ p.name }}</div><div class="pmeta">{{ fmtDate(p.date) }}</div></div></div>
            <div class="pstats"><div><b>{{ p.ids.length }}</b>道题</div><div><b>{{ questionsOf(p).reduce((s, q) => s + q.score, 0) }}</b>总分</div><div><b>{{ recordCount(p.id) }}</b>次测试</div></div>
            <div class="pfoot"><span style="font-size:12px;color:var(--muted)">{{ firstPoint(p) }}</span><a class="btn btn-primary" @click="start(p.id)">开始测试</a></div>
          </div>
          <div v-if="!studentStore.papers.length" class="empty-note" style="grid-column:1/-1">还没有可用试卷。请先在「智能组卷」页组卷并保存。<br /><a @click="router.push('/student/paper-gen')">前往智能组卷 →</a></div>
        </div>
      </div>

      <div class="section">
        <h2>测试记录 <span id="recordBadge" class="badge">共 {{ sortedRecords.length }} 条</span></h2>
        <div class="table-card"><table class="doc-table"><thead><tr><th>试卷</th><th>得分</th><th>正确率</th><th>用时</th><th>测试时间</th><th>操作</th></tr></thead><tbody id="recordBody">
          <tr v-for="r in sortedRecords" :key="r.id"><td class="name">{{ r.paperName }}</td><td class="score" :class="scoreClass(r.accuracy)">{{ r.score }} / {{ r.total }}</td><td class="score" :class="scoreClass(r.accuracy)">{{ r.accuracy }}%</td><td>{{ fmtDuration(r.duration) }}</td><td style="color:var(--muted);font-size:13px">{{ fmtDate(r.ts) }}</td><td class="op"><a @click="result(r.id)">查看结果</a><span class="danger" @click="remove(r.id)">删除</span></td></tr>
          <tr v-if="!sortedRecords.length"><td colspan="6" style="text-align:center;color:var(--muted);padding:28px">暂无测试记录，选一套试卷开始吧</td></tr>
        </tbody></table></div>
      </div>
    </main>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
    </div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { studentStore, fmtDate, type Question } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const router = useRouter()
const err = ref('')
const summary = ref<any>(null)
onMounted(async () => {
  await connectBackend()
  try { summary.value = await eduApi.classStats({ scope: 'student' }) } catch (e: any) { err.value = e?.message || '加载统计失败' }
})
const questionsOf = (p: { ids: string[] }) => studentStore.questions.filter((q) => p.ids.includes(q.id)) as Question[]
const recordCount = (id: string) => studentStore.records.filter((r) => r.paperId === id).length
// 后端 question.point 可能是知识点 ID；先从知识点目录映射成名称，避免卡片出现 hash 串
const pointName = (id?: string) => {
  if (!id) return '综合知识点'
  const hit = studentStore.kb.cats.find((c) => c.id === id)
  if (hit) return hit.name
  return /^[0-9a-f]{16,}$/i.test(id) ? '综合知识点' : id
}
const firstPoint = (p: { ids: string[] }) => pointName(questionsOf(p)[0]?.point)
const sortedRecords = computed(() => [...studentStore.records].sort((a, b) => b.ts - a.ts))
const stats = computed(() => {
  const rs = sortedRecords.value
  const s = summary.value || {}
  return [
    { label: '可用试卷', value: studentStore.papers.length },
    { label: '已完成测试', value: Number(s.testCount ?? rs.length) },
    { label: '平均正确率', value: `${Number(s.avg ?? (rs.length ? Math.round(rs.reduce((a, r) => a + r.accuracy, 0) / rs.length) : 0))}%` },
    { label: '累计用时', value: fmtDuration(Number(s.totalDuration ?? rs.reduce((a, r) => a + r.duration, 0))) },
  ]
})
const scoreClass = (n: number) => n >= 80 ? 'high' : n >= 60 ? 'mid' : 'low'
const fmtDuration = (minutes: number) => `${minutes} 分 0 秒`
const start = (id: string) => router.push({ path: '/student/test-take', query: { id } })
const result = (id: string) => router.push({ path: '/student/test-result', query: { rid: id } })
const remove = async (id: string) => {
  if (!window.confirm('删除这条测试记录？')) return
  err.value = ''
  try { await eduApi.deleteRecord(id); await connectBackend() }
  catch (e: any) { err.value = e?.message || '删除失败' }
}
</script>

<style scoped src="@/styles/student/test-center.css"></style>
