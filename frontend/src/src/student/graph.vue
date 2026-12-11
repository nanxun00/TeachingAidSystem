<template>
  <StudentShell title="知识图谱">
    <div class="page-head"><div><div class="page-title">知识图谱</div><div class="page-sub">课程、章节与知识点的关系可视化</div></div><div class="row"><select v-model="course" class="select" style="width:170px"><option value="全部">全部课程</option><option v-for="c in studentStore.kb.courses" :key="c.id">{{ c.name }}</option></select><select v-model="pointFilter" class="select" style="width:170px"><option value="">全部知识点</option><option v-for="c in studentStore.kb.cats" :key="c.id">{{ c.name }}</option></select><button class="btn btn-primary" @click="tip='图谱已生成'">生成知识图谱</button></div></div>

    <div class="grid g4" style="margin-bottom:16px"><div v-for="s in stats" :key="s.label" class="card stat"><div class="label">{{ s.label }}</div><div class="num">{{ s.value }}</div></div></div>

    <div class="graph-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">知识关系图</span><span class="small muted">点击节点查看详情</span></div>
        <div class="card-body">
          <svg viewBox="0 0 860 460" style="width:100%;height:auto;background:linear-gradient(180deg,#f8fafc,#fff);border-radius:10px;border:1px solid var(--line)">
            <line v-for="(e,i) in edges" :key="'e'+i" :x1="e.x1" :y1="e.y1" :x2="e.x2" :y2="e.y2" :stroke="e.dash?'#cbd5e1':'#bfdbfe'" :stroke-width="e.dash?1.5:2" :stroke-dasharray="e.dash?'5 4':''" />
            <g v-for="n in nodes" :key="n.id" @click="selected=n" style="cursor:pointer">
              <circle :cx="n.x" :cy="n.y" :r="n.r" :fill="n.fill" stroke="#fff" stroke-width="2" />
              <text :x="n.x" :y="n.y+n.r+15" text-anchor="middle" font-size="11" fill="#475569">{{ n.label }}</text>
            </g>
          </svg>
        </div>
      </div>
      <div>
        <div class="card" style="margin-bottom:16px"><div class="card-head"><span class="card-title">节点详情</span></div><div class="card-body">
          <template v-if="selected"><div class="strong" style="font-size:16px">{{ selected.label }}</div><div class="small muted" style="margin:4px 0 12px">{{ selected.kind }}</div>
            <div v-if="selected.kind==='知识点'" class="small">关联资料：<b>{{ matsOf(selected.label).length }}</b> 份</div>
            <div v-for="m in matsOf(selected.label)" :key="m.id" class="small" style="padding:5px 0;border-bottom:1px solid var(--line)">{{ m.name }}</div>
          </template><div v-else class="small muted">点击图中的节点查看详情</div>
        </div></div>
        <div class="card"><div class="card-head"><span class="card-title">章节知识点分布</span></div><div class="card-body">
          <div v-for="ch in chapterStats" :key="ch.name" class="bar-row"><span class="small" style="width:130px">{{ ch.name }}</span><div class="bar-track" style="flex:1"><div class="bar-fill" :style="{width:ch.pct+'%'}"></div></div><b class="small">{{ ch.count }}</b></div>
        </div></div>
      </div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore } from '@/stores/demoData'

const course = ref('全部'); const pointFilter = ref(''); const tip = ref('')
const nodes = computed(() => {
  const list: { id: string; label: string; kind: string; x: number; y: number; r: number; fill: string }[] = []
  const courses = course.value === '全部' ? studentStore.kb.courses : studentStore.kb.courses.filter((c) => c.name === course.value)
  courses.forEach((c, ci) => {
    const cx = 150 + ci * 280
    list.push({ id: c.id, label: c.name, kind: '课程', x: cx, y: 70, r: 28, fill: '#c4b5fd' })
    studentStore.kb.chapters.filter((ch) => ch.course === c.name).forEach((ch, hi) => {
      const hx = cx - 70 + hi * 70
      list.push({ id: ch.id, label: ch.name, kind: '章节', x: hx, y: 200, r: 19, fill: '#93c5fd' })
      studentStore.kb.cats.filter((cat) => cat.chapter === ch.name).forEach((cat, pi) => {
        if (pointFilter.value && cat.name !== pointFilter.value) return
        list.push({ id: cat.id, label: cat.name, kind: '知识点', x: hx - 22 + pi * 22, y: 340, r: 12, fill: '#6ee7b7' })
      })
    })
  })
  return list
})
const edges = computed(() => {
  const arr: { x1: number; y1: number; x2: number; y2: number; dash: boolean }[] = []
  nodes.value.forEach((n) => {
    if (n.kind === '章节') { const p = nodes.value.find((x) => x.kind === '课程' && Math.abs(x.x - n.x) < 160); if (p) arr.push({ x1: p.x, y1: p.y, x2: n.x, y2: n.y, dash: false }) }
    if (n.kind === '知识点') { const p = nodes.value.find((x) => x.kind === '章节' && Math.abs(x.x - n.x) < 45); if (p) arr.push({ x1: p.x, y1: p.y, x2: n.x, y2: n.y, dash: false }) }
  })
  if (nodes.value.length > 6) arr.push({ x1: nodes.value[0].x, y1: nodes.value[0].y, x2: nodes.value[nodes.value.length - 1].x, y2: nodes.value[nodes.value.length - 1].y, dash: true })
  return arr
})
const stats = computed(() => [
  { label: '课程', value: studentStore.kb.courses.length }, { label: '章节', value: studentStore.kb.chapters.length },
  { label: '知识点', value: studentStore.kb.cats.length }, { label: '资料', value: studentStore.kb.mats.length },
])
const selected = ref<{ label: string; kind: string } | null>(null)
const matsOf = (cat: string) => studentStore.kb.mats.filter((m) => m.cat === cat)
const chapterStats = computed(() => studentStore.kb.chapters.map((ch) => {
  const count = studentStore.kb.cats.filter((c) => c.chapter === ch.name).length
  return { name: ch.name, count, pct: count * 18 }
}))
</script>

<style scoped>
.graph-layout { display: grid; grid-template-columns: 1fr 300px; gap: 16px; align-items: start; }
.bar-row { display: flex; align-items: center; gap: 8px; margin: 10px 0; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .graph-layout { grid-template-columns: 1fr; } }
</style>
