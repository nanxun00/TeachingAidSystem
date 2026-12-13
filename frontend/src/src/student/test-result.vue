<template>
  <StudentShell title="测试结果">
    <div class="page-head"><div><div class="page-title">测试结果</div><div class="page-sub">{{ record?.paperName ?? '测试记录' }} · {{ fmtTime(record?.ts) }}</div></div><div class="row"><button class="btn" @click="router.push('/student/test-center.html')">返回测试中心</button><button class="btn btn-primary" @click="router.push('/student/learning-analysis.html')">查看学情分析</button></div></div>
    <template v-if="record">
      <div class="grid g4" style="margin-bottom:16px"><div v-for="s in stats" :key="s.label" class="card stat"><div class="label">{{ s.label }}</div><div class="num" :style="{color:s.color}">{{ s.value }}</div></div></div>
      <div class="grid g2">
        <div class="card"><div class="card-head"><span class="card-title">本次薄弱知识点</span></div><div class="card-body">
          <div v-if="weak.length"><div v-for="p in weak" :key="p" class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--line)"><span>{{ p }}</span><span class="tag tag-orange">需加强</span></div></div>
          <div v-else class="small muted">全部知识点掌握良好 🎉</div>
        </div></div>
        <div class="card"><div class="card-head"><span class="card-title">答题概览</span></div><div class="card-body"><div class="score-ring" :style="{background:ring}"><div class="hole"><b>{{ record.accuracy }}%</b><span>正确率</span></div></div></div></div>
      </div>
      <div class="card" style="margin-top:16px"><div class="card-head"><span class="card-title">逐题结果</span><span class="small muted">绿=正确 / 红=错误 / 黄=未答或主观题</span></div><div class="card-body">
        <div v-for="(it,i) in record.items" :key="i" class="qres" :class="cls(it)">
          <div class="row" style="justify-content:space-between"><b>{{ i+1 }}. {{ questionOf(it.qid)?.stem ?? '题目' }}</b><span class="tag" :class="it.correct?'tag-green':it.answer?'tag-red':'tag-orange'">{{ it.correct?'正确':it.answer?'错误':'未作答' }}</span></div>
          <div class="small muted" style="margin-top:6px">你的答案：{{ it.answer || '—' }} · 正确答案：{{ questionOf(it.qid)?.answer ?? '—' }} · 知识点：{{ it.point }}</div>
        </div>
      </div></div>
    </template>
    <div v-else class="card empty"><div class="big">📊</div>未找到该测试记录<a style="display:block;margin-top:12px" @click="router.push('/student/test-center.html')">返回测试中心</a></div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, fmtTime } from '@/stores/demoData'

const route = useRoute(); const router = useRouter()
const record = computed(() => studentStore.records.find((r) => r.id === route.query.rid) ?? studentStore.records[0])
const stats = computed(() => [
  { label: '得分', value: record.value ? `${record.value.score}/${record.value.total}` : '—', color: '#6d28d9' },
  { label: '正确率', value: record.value ? record.value.accuracy + '%' : '—', color: '#2563eb' },
  { label: '用时', value: record.value ? record.value.duration + ' 分钟' : '—', color: '#0891b2' },
  { label: '正确题数', value: record.value ? `${record.value.items.filter((i) => i.correct).length}/${record.value.items.length}` : '—', color: '#16a34a' },
])
const weak = computed(() => record.value ? [...new Set(record.value.items.filter((i) => !i.correct).map((i) => i.point))] : [])
const ring = computed(() => { const p = record.value?.accuracy ?? 0; return `conic-gradient(#6d28d9 ${p}%, #ede9fe ${p}% 100%)` })
const questionOf = (qid: string) => studentStore.questions.find((q) => q.id === qid)
const cls = (it: { correct: boolean; answer: string }) => it.correct ? 'ok' : it.answer ? 'bad' : 'warn'
</script>

<style scoped>
.score-ring { width: 150px; height: 150px; border-radius: 50%; display: grid; place-items: center; margin: 0 auto; }
.hole { width: 104px; height: 104px; border-radius: 50%; background: #fff; display: grid; place-content: center; text-align: center; }
.hole b { font-size: 26px; color: var(--ink); } .hole span { font-size: 12px; color: var(--ink-3); }
.qres { padding: 12px 14px; border-radius: 9px; margin-bottom: 10px; border-left: 3px solid #cbd5e1; background: #f8fafc; }
.qres.ok { border-left-color: #16a34a; background: #f0fdf4; } .qres.bad { border-left-color: #dc2626; background: #fef2f2; } .qres.warn { border-left-color: #d97706; background: #fffbeb; }
</style>
