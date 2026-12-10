<template>
  <StudentShell title="学情分析">
    <div class="page-head">
      <div><div class="page-title">学情分析</div><div class="page-sub">基于 {{ studentStore.records.length }} 条真实测试记录计算</div></div>
      <div class="row"><button class="btn btn-primary" @click="generate">生成分析报告</button><button class="btn" @click="print">打印报告</button></div>
    </div>

    <div class="card" style="margin-bottom:16px"><div class="card-body">
      <div class="row"><span class="strong">分析范围：</span>
        <span v-for="m in modes" :key="m.key" class="chip" :class="{active:mode===m.key}" @click="mode=m.key">{{ m.name }}</span>
        <span class="spacer"></span><button class="btn btn-sm" @click="selectAll">全选</button><button class="btn btn-sm" @click="selected=[]">清空</button>
      </div>
      <div v-if="mode!=='all'" class="chips" style="margin-top:12px"><span v-for="r in studentStore.records" :key="r.id" class="chip" :class="{active:selected.includes(r.id)}" @click="toggleRec(r.id)">{{ r.paperName }} · {{ fmtDate(r.ts) }}</span></div>
    </div></div>

    <template v-if="generated">
      <div class="cover"><div class="badge">학 learning report</div><h1>学情分析报告</h1><p>教学辅助系统 · 智能学情诊断</p><div class="small">报告编号：{{ reportNo }} · 生成时间：{{ fmtTime(Date.now()) }}</div></div>

      <div class="card section"><div class="card-head"><span class="card-title">01 学情报告概览</span></div><div class="card-body"><div class="grid g4">
        <div v-for="s in stats" :key="s.label" class="stat"><div class="label">{{ s.label }}</div><div class="num">{{ s.value }}</div></div>
      </div><p class="muted" style="margin-top:14px">{{ summary }}</p></div></div>

      <div class="grid g2" style="margin-top:16px">
        <div class="card"><div class="card-head"><span class="card-title">02 四维能力画像</span></div><div class="card-body"><svg viewBox="0 0 300 260" style="width:100%">
          <polygon v-for="r in [1,0.75,0.5,0.25]" :key="r" :points="radarPoints(r)" fill="none" stroke="#e2e8f0" />
          <line v-for="(a,i) in axes" :key="i" x1="150" y1="130" :x2="150+Math.cos(a)*100" :y2="130+Math.sin(a)*100" stroke="#e2e8f0" />
          <polygon :points="radarPoints(1,true)" fill="rgba(109,40,217,.2)" stroke="#6d28d9" stroke-width="2" />
          <text v-for="(d,i) in dims" :key="d.name" :x="150+Math.cos(axes[i])*124" :y="130+Math.sin(axes[i])*124+4" text-anchor="middle" font-size="11" fill="#475569">{{ d.name }} {{ d.value }}</text>
        </svg></div></div>
        <div class="card"><div class="card-head"><span class="card-title">正确率趋势</span></div><div class="card-body"><svg viewBox="0 0 420 220" style="width:100%">
          <line v-for="y in [20,70,120,170,220]" :key="y" x1="30" :y1="y" x2="410" :y2="y" stroke="#e2e8f0" />
          <polyline :points="trendPoints" fill="none" stroke="#6d28d9" stroke-width="2.5" />
          <circle v-for="(p,i) in trendData" :key="i" :cx="p.x" :cy="p.y" r="4" fill="#6d28d9" />
          <text x="8" y="24" font-size="10" fill="#94a3b8">100</text><text x="12" y="174" font-size="10" fill="#94a3b8">0</text>
        </svg><div class="small muted" style="text-align:center">共 {{ trendData.length }} 次测试</div></div></div>
      </div>

      <div class="card section" style="margin-top:16px"><div class="card-head"><span class="card-title">03 知识点与题型掌握度</span></div><div class="card-body"><div class="grid g2">
        <div><h4 class="small muted" style="margin-bottom:10px">知识点掌握度</h4><div v-for="p in pointStats" :key="p.name" class="bar-row"><span style="width:150px" class="small">{{ p.name }}</span><div class="bar-track" style="flex:1"><div class="bar-fill" :style="{width:p.pct+'%',background:p.pct>=80?'#16a34a':p.pct>=60?'#d97706':'#dc2626'}"></div></div><b class="small">{{ p.pct }}%</b></div></div>
        <div><h4 class="small muted" style="margin-bottom:10px">题型正确率</h4><div v-for="t in typeStats" :key="t.name" class="bar-row"><span style="width:120px" class="small">{{ t.name }}</span><div class="bar-track" style="flex:1"><div class="bar-fill" :style="{width:t.pct+'%',background:'#6d28d9'}"></div></div><b class="small">{{ t.pct }}%</b></div></div>
      </div></div></div>

      <div class="card section" style="margin-top:16px"><div class="card-head"><span class="card-title">04 AI 学习建议</span></div><div class="card-body"><div v-for="a in advice" :key="a.t" class="advice"><b>{{ a.t }}</b><p class="small muted">{{ a.d }}</p></div></div></div>
    </template>
    <div v-else class="card empty"><div class="big">▤</div>选择分析范围后点击"生成分析报告"</div>

    <div v-if="noticeOpen" class="modal-mask" @click.self="noticeOpen=false"><div class="modal"><div class="modal-head"><span>系统公告</span><span class="x" @click="noticeOpen=false">×</span></div><div class="modal-body"><h3>{{ studentStore.notices[0]?.title }}</h3><p style="margin-top:10px">{{ studentStore.notices[0]?.content }}</p></div><div class="modal-foot"><button class="btn" @click="noticeOpen=false">知道了</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, fmtDate, fmtTime } from '@/stores/demoData'

const modes = [{ key: 'all', name: '全部记录' }, { key: 'one', name: '指定考试' }, { key: 'multi', name: '多套考试' }]
const mode = ref('all'); const selected = ref<string[]>([]); const generated = ref(false)
const reportNo = ref(''); const tip = ref(''); const noticeOpen = ref(true)
const used = computed(() => mode.value === 'all' ? studentStore.records : studentStore.records.filter((r) => selected.value.includes(r.id)))
const selectAll = () => { selected.value = studentStore.records.map((r) => r.id) }
const toggleRec = (id: string) => { selected.value = selected.value.includes(id) ? selected.value.filter((x) => x !== id) : [...selected.value, id] }
const generate = () => { if (!used.value.length) { tip.value = '请先选择至少一条测试记录'; window.setTimeout(() => { tip.value = '' }, 2200); return } generated.value = true; reportNo.value = 'RPT-' + uid().toUpperCase().slice(0, 6) }
const print = () => { if (!generated.value) return generate(); window.print() }

const stats = computed(() => [
  { label: '参考次数', value: used.value.length },
  { label: '平均得分', value: Math.round(used.value.reduce((s, r) => s + r.score, 0) / Math.max(1, used.value.length)) },
  { label: '平均正确率', value: Math.round(used.value.reduce((s, r) => s + r.accuracy, 0) / Math.max(1, used.value.length)) + '%' },
  { label: '累计用时', value: used.value.reduce((s, r) => s + r.duration, 0) + ' 分钟' },
])
const summary = computed(() => `本次分析覆盖 ${used.value.length} 次测试，平均正确率 ${stats.value[2].value}。整体表现${Number(String(stats.value[2].value).replace('%','')) >= 80 ? '优秀' : '良好'}，建议继续巩固下列薄弱知识点。`)
const dims = computed(() => {
  const pts = used.value.flatMap((r) => r.items)
  const calc = (types: string[]) => { const arr = pts.filter((p) => types.includes(p.type)); return arr.length ? Math.round(arr.filter((p) => p.correct).length / arr.length * 100) : 0 }
  return [
    { name: '单选掌握', value: calc(['单选题']) }, { name: '判断掌握', value: calc(['判断题']) },
    { name: '简答掌握', value: calc(['简答题']) }, { name: '综合应用', value: Math.round(used.value.reduce((s, r) => s + r.accuracy, 0) / Math.max(1, used.value.length)) },
  ]
})
const axes = [-Math.PI / 2, 0, Math.PI / 2, Math.PI]
const radarPoints = (scale: number, real = false) => axes.map((a, i) => {
  const v = real ? dims.value[i].value / 100 : scale
  return `${150 + Math.cos(a) * 100 * v},${130 + Math.sin(a) * 100 * v}`
}).join(' ')
const trendData = computed(() => [...used.value].reverse().map((r, i) => ({ x: 40 + i * (340 / Math.max(1, used.value.length - 1)), y: 200 - r.accuracy * 1.7 })))
const trendPoints = computed(() => trendData.value.map((p) => `${p.x},${p.y}`).join(' '))
const pointStats = computed(() => {
  const map = new Map<string, { c: number; t: number }>()
  used.value.flatMap((r) => r.items).forEach((it) => { const e = map.get(it.point) ?? { c: 0, t: 0 }; e.t++; if (it.correct) e.c++; map.set(it.point, e) })
  return [...map.entries()].map(([name, v]) => ({ name, pct: Math.round(v.c / v.t * 100) }))
})
const typeStats = computed(() => {
  const map = new Map<string, { c: number; t: number }>()
  used.value.flatMap((r) => r.items).forEach((it) => { const e = map.get(it.type) ?? { c: 0, t: 0 }; e.t++; if (it.correct) e.c++; map.set(it.type, e) })
  return [...map.entries()].map(([name, v]) => ({ name, pct: Math.round(v.c / v.t * 100) }))
})
const advice = [
  { t: '第一阶段 · 查漏补缺', d: '重点复习正确率低于 70% 的知识点，结合知识库中的课件与视频重新学习。' },
  { t: '第二阶段 · 针对练习', d: '使用智能组卷功能，选择薄弱知识点生成专项练习卷，每周完成 2 套。' },
  { t: '第三阶段 · 综合提升', d: '完成综合模拟测试，检验学习成效，保持错题回顾的习惯。' },
]
</script>

<style scoped>
.cover { text-align: center; padding: 36px 20px; margin-bottom: 16px; border-radius: 14px; color: #fff; background: linear-gradient(130deg, #5b21b6, #4338ca 55%, #1d4ed8); }
.cover h1 { font-size: 30px; margin: 10px 0 6px; } .cover p { opacity: .85; }
.badge { display: inline-block; padding: 4px 12px; border-radius: 99px; background: rgba(255,255,255,.16); font-size: 12px; }
.section { margin-bottom: 16px; }
.bar-row { display: flex; align-items: center; gap: 10px; margin: 9px 0; }
.advice { padding: 12px 14px; border-radius: 9px; background: #f8fafc; margin-bottom: 10px; border-left: 3px solid #6d28d9; }
.advice p { margin-top: 4px; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media print { .topbar, .page-head, .card-head { display: none !important; } }
</style>
