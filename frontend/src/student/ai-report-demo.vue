<template>
  <div class="page-root">
    <div class="topbar">
      <span class="logo">教学辅助系统</span><span class="sep"></span><span class="c">学情分析 / AI 报告</span>
      <span class="spacer"></span>
      <button class="tb-btn" @click="print">打印</button>
      <button class="tb-btn blue" @click="generate">重新生成</button>
    </div>

    <div class="sheet">
      <div class="cover">
        <div class="in">
          <div class="eyebrow">AI LEARNING ANALYTICS · 教学辅助系统</div>
          <h1>AI 学情分析报告</h1>
          <div class="who">
            <span>分析对象 <b>{{ user.name }}</b></span>
            <span>数据范围 <b>近 {{ stats.testCount }} 次测试 / {{ stats.objCount }} 道客观题</b></span>
            <span>生成时间 <b>{{ generatedAt }}</b></span>
          </div>
        </div>
        <div class="no">REPORT NO.<b>{{ reportNo }}</b></div>
      </div>

      <div class="hero">
        <div class="bigscore">
          <div class="ring"><svg viewBox="0 0 150 150"><circle cx="75" cy="75" r="61" fill="none" stroke="#eef1f5" stroke-width="11" /><circle cx="75" cy="75" r="61" fill="none" stroke="#2563eb" stroke-width="11" stroke-linecap="round" :stroke-dasharray="`${dash} 383`" /></svg><div class="n"><b>{{ stats.avg }}</b><span>综合学情指数</span></div></div>
          <div class="grade">整体评级 <b>{{ grade }}</b></div>
        </div>
        <div class="metrics">
          <div class="metric"><div class="k">平均正确率</div><div class="v">{{ stats.avg }}<small>%</small></div><div class="d up">来自真实测试记录</div></div>
          <div class="metric"><div class="k">累计测试</div><div class="v">{{ stats.testCount }}<small> 次</small></div><div class="d">共 {{ stats.objCount }} 道客观题</div></div>
          <div class="metric"><div class="k">平均单题用时</div><div class="v">{{ stats.avgTime }}<small> 秒</small></div><div class="d">来自逐题记录</div></div>
          <div class="metric"><div class="k">薄弱知识点</div><div class="v">{{ weakCount }}<small> 个</small></div><div class="d">正确率低于 70%</div></div>
        </div>
      </div>

      <div class="body">
        <div class="block">
          <div class="bh"><span class="idx">01</span><h2>AI 综合诊断</h2><span class="note">基于全量答题数据的分析结论</span></div>
          <div class="ai-quote">
            <p>{{ reportText }}</p>
            <div class="tags"><span v-for="t in reportTags" :key="t.text" :class="t.kind">{{ t.text }}</span></div>
          </div>
        </div>

        <div class="block">
          <div class="bh"><span class="idx">02</span><h2>正确率趋势</h2><span class="note">来自后端聚合</span></div>
          <div class="mastery">
            <div class="mrow" v-for="(v, i) in stats.trend" :key="i"><span class="n">第 {{ i + 1 }} 次</span><span class="t"><i :style="{ width: v + '%', background: barColor(v) }" /></span><span class="v">{{ v }}%</span></div>
            <div v-if="!stats.trend.length" class="note">暂无测试记录</div>
          </div>
        </div>

        <div class="block">
          <div class="bh"><span class="idx">03</span><h2>知识点与题型正确率</h2><span class="note">低正确率优先复习</span></div>
          <div class="mastery">
            <div><h4>知识点</h4><div v-for="p in pointStats" :key="p.name" class="mrow"><span class="n">{{ p.name }}</span><span class="t"><i :style="{ width: p.rate + '%', background: barColor(p.rate) }" /></span><span class="v">{{ p.rate }}%</span><span class="lv" :class="lvClass(p.rate)">{{ lvText(p.rate) }}</span></div></div>
            <div><h4>题型</h4><div v-for="t in typeStats" :key="t.k" class="mrow"><span class="n">{{ t.k }}</span><span class="t"><i :style="{ width: t.rate + '%', background: barColor(t.rate) }" /></span><span class="v">{{ t.rate }}%</span></div></div>
          </div>
        </div>
      </div>
    </div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { studentStore, fmtTime } from '@/stores/demoData'
import { eduApi } from '@/api'

const user = studentStore.currentUser
const err = ref('')
const stats = ref<any>({ testCount: 0, objCount: 0, avg: 0, avgTime: 0, trend: [], pts: [], types: [] })
const reportText = ref('正在加载学情数据…')
const reportTags = ref<{ text: string; kind: string }[]>([])
const generatedAt = ref(fmtTime(Date.now()))
const reportNo = computed(() => `AR-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-01`)
const dash = computed(() => (Number(stats.value.avg || 0) / 100 * 383).toFixed(2))
const grade = computed(() => { const a = Number(stats.value.avg || 0); return a >= 85 ? '优秀' : a >= 75 ? '良好' : a >= 60 ? '及格' : '需加强' })
const pointStats = computed(() => Array.isArray(stats.value.pts) ? stats.value.pts : [])
const typeStats = computed(() => Array.isArray(stats.value.types) ? stats.value.types : [])
const weakCount = computed(() => pointStats.value.filter((p: any) => Number(p.rate) < 70).length)
const barColor = (pct: number) => pct >= 80 ? '#0e9f8a' : pct >= 60 ? '#2563eb' : '#d0524a'
const lvClass = (pct: number) => pct >= 80 ? 'g' : pct >= 60 ? 'y' : 'r'
const lvText = (pct: number) => pct >= 80 ? '掌握' : pct >= 60 ? '一般' : '薄弱'

const loadStats = async () => {
  try {
    const s: any = await eduApi.classStats({ scope: 'student' })
    stats.value = s || stats.value
  } catch (e: any) { err.value = e?.message || '加载学情统计失败' }
}
const generate = async () => {
  err.value = ''
  try {
    const res: any = await eduApi.aiAnalysis({ scope: 'student', reportType: 'report', paperScope: 'all', paperIds: [] })
    const full = res?.report?.full || res?.full
    if (full && String(full).trim()) { reportText.value = String(full); reportTags.value = res?.report?.tags || [] }
    else { reportText.value = 'AI 分析服务暂未返回报告正文，以下为后端真实统计数据。'; reportTags.value = [] }
    await loadStats()
    generatedAt.value = fmtTime(Date.now())
  } catch (e: any) { err.value = e?.message || '生成报告失败' }
}
onMounted(() => { void loadStats(); void generate() })
const print = () => window.print()
</script>

<style scoped src="@/styles/student/ai-report-demo.css"></style>
