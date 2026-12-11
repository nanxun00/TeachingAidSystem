<template>
  <StudentShell title="测试结果">
  <div class="page-root">
    <main id="main" class="main" :hidden="!record">
      <div class="page-head">
        <div><h1>测试结果</h1><div class="sub" id="subTitle">{{ record?.paperName ?? '测试记录' }} · {{ fmtTime(record?.ts) }} · 用时 {{ record?.duration ?? 0 }} 分钟</div></div>
        <div style="display:flex;gap:9px;flex-wrap:wrap"><a class="btn btn-primary" @click="router.push('/student/learning-analysis')">查看学情分析</a><a class="btn btn-ghost" @click="downloadResultPdf">导出 PDF</a><a class="btn btn-ghost" @click="router.push('/student/test-center')">返回测试中心</a></div>
      </div>

      <template v-if="record">
        <div class="score-hero">
          <div id="ring" class="score-ring">
            <svg viewBox="0 0 170 170"><circle cx="85" cy="85" r="68" fill="none" stroke="#edf0f5" stroke-width="13" /><circle cx="85" cy="85" r="68" fill="none" :stroke="ringColor" stroke-width="13" stroke-linecap="round" stroke-dasharray="427" :stroke-dashoffset="427 * (1 - record.accuracy / 100)" transform="rotate(-90 85 85)" /></svg>
            <div class="c"><b id="scoreNum">{{ record.score }}</b><span>得分</span></div>
          </div>
          <div class="hero-stats">
            <div class="hs"><div class="l">总分</div><div class="v" id="totalNum">{{ record.total }}</div></div>
            <div class="hs"><div class="l">正确率</div><div class="v" id="accNum">{{ record.accuracy }}%</div></div>
            <div class="hs"><div class="l">答对题数</div><div class="v ok" id="rightNum">{{ correctCount }} / {{ record.items.length }}</div></div>
            <div class="hs"><div class="l">总耗时</div><div class="v warn" id="timeNum">{{ record.duration }} 分钟</div></div>
          </div>
        </div>

        <div id="weakSection" class="section" :hidden="!weak.length">
          <h2>本次薄弱知识点</h2>
          <div class="weak-box"><h4>以下知识点建议优先复习</h4><div id="weakList"><div v-for="p in weak" :key="p" class="weak-row"><span>{{ p }}</span><b>错 {{ wrongCount(p) }} 题</b></div></div></div>
        </div>

        <div class="section">
          <h2>逐题结果 <span class="badge">绿=正确 · 红=错误 · 黄=未答或主观题</span></h2>
          <div id="qList">
            <div v-for="(it,i) in record.items" :key="i" class="qcard" :class="cls(it)">
              <div class="qc-head"><span>第 {{ i + 1 }} 题</span><span class="tag">{{ it.type }}</span><span>{{ it.point }}</span><span>{{ it.score }} 分</span><span>{{ it.answer ? '已作答' : '未作答' }}</span><span class="result-tag" :class="it.correct?'ok':'no'">{{ it.correct?'正确':it.answer?'错误':'未答' }}</span></div>
              <div class="qstem">{{ i+1 }}. {{ questionOf(it.qid)?.stem ?? '题目' }}</div>
              <div class="qans"><span class="l">你的答案：</span><span :class="it.correct?'ok':'no'">{{ it.answer || '—' }}</span><span class="l">正确答案：</span><span class="ok">{{ correctAnswerOf(it.qid) ?? questionOf(it.qid)?.answer ?? '—' }}</span></div>
            </div>
          </div>
        </div>
      </template>
    </main>

    <div id="notFound" class="main" :hidden="!!record"><div class="empty">未找到该测试记录。<br /><br /><a @click="router.push('/student/test-center')">返回测试中心 →</a></div></div>
    </div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, fmtTime } from '@/stores/demoData'
import { eduApi } from '@/api'

const route = useRoute(); const router = useRouter()
const downloadResultPdf = async () => {
  if (!rid.value) return
  try {
    const blob = await eduApi.pdfResult(rid.value)
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `测试结果-${rid.value}.pdf`; a.click(); URL.revokeObjectURL(a.href)
  } catch { /* 导出失败静默 */ }
}
const remote = ref<any>(null)
const rid = computed(() => String(route.query.rid || route.query.id || ''))
onMounted(async () => {
  if (!rid.value) return
  try {
    const res: any = await eduApi.examResult(rid.value)
    remote.value = res
  } catch { remote.value = null }
})
const parseItems = (v: any): any[] => {
  if (Array.isArray(v)) return v
  if (typeof v === 'string') { try { const a = JSON.parse(v); return Array.isArray(a) ? a : [] } catch { return [] } }
  return []
}
const record = computed(() => {
  const r: any = remote.value?.record ?? studentStore.records.find((x) => x.id === rid.value) ?? null
  if (r && typeof r.items === 'string') { r.items = parseItems(r.items) }
  return r
})
const details = computed(() => remote.value?.details ?? [])
const correctCount = computed(() => record.value?.items?.filter((i: any) => i.correct).length ?? record.value?.correctCount ?? 0)
const weak = computed(() => remote.value?.weakPoints?.length ? remote.value.weakPoints.map((w: any) => w.name) : (record.value ? [...new Set(record.value.items.filter((i: any) => !i.correct).map((i: any) => i.point))] : []))
const wrongCount = (point: string) => record.value?.items?.filter((i: any) => i.point === point && !i.correct).length ?? 0
const ringColor = computed(() => { const p = record.value?.accuracy ?? 0; return p >= 80 ? '#1a9e55' : p >= 60 ? '#b4793a' : '#d33' })
const questionOf = (qid: string) => studentStore.questions.find((q) => q.id === qid)
const correctAnswerOf = (qid: string) => details.value.find((d: any) => String(d.qid) === String(qid))?.correctAnswer
const cls = (it: { correct: boolean; answer: string }) => it.correct ? 'right' : it.answer ? 'wrong' : 'skip'
</script>

<style scoped src="@/styles/student/test-result.css"></style>
