<template>
  <StudentShell title="知识图谱">
  <div class="page-root">

    <main class="kb-main">
      <div class="kb-toolbar">
        <div class="crumb">课程知识库 / <b>知识图谱</b></div>
        <div class="tools"><select id="courseSel" v-model="course" class="input" style="width:auto;min-width:210px" :title="course"><option value="全部">全部课程</option><option v-for="c in studentStore.kb.courses" :key="c.id" :value="c.name" :title="c.name">{{ c.name }}</option></select><button id="btnGen" class="btn btn-primary" @click="regen">生成知识图谱</button></div>
      </div>
      <div class="stat-cards"><div v-for="s in stats" :key="s.label" class="stat-card"><div class="num">{{ s.value }}</div><div class="lbl">{{ s.label }}</div></div></div>

      <div v-if="graphOverview" class="ai-overview" style="margin-top:12px;padding:12px 16px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;color:#1e3a8a;line-height:1.7">
        <b>大模型概览：</b>{{ graphOverview }}
      </div>

      <div class="section">
        <h2>课程知识图谱 <span id="graphBadge" class="badge">{{ nodes.length }} 个节点 · {{ edges.length }} 条关系</span></h2>
        <div class="graph-layout">
          <aside class="panel">
            <h3>章节 / 知识点</h3>
            <div id="pointList" class="point-list">
              <template v-for="co in visibleCourses" :key="co.id">
                <div class="ptgroup">{{ co.name }}</div>
                <div v-for="ch in chaptersOf(co.id)" :key="ch.id" class="ptchap">{{ ch.name }}</div>
                <div v-for="p in pointsOfCourse(co.id)" :key="p.id" class="point" :class="{active:selected?.id===p.id}" @click="selected={id:p.id,label:p.name,kind:'知识点'}">{{ p.name }}</div>
              </template>
            </div>
            <div class="side-note">图谱按「课程 → 章节 → 知识点」展开：大节点为课程，中节点为章节，小节点为知识点。<br />点击节点可查看所属章节与关联资料。</div>
          </aside>

          <div class="graph-canvas">
            <svg id="graphSvg" viewBox="0 0 760 500" preserveAspectRatio="xMidYMid meet" @wheel.prevent="onWheel">
              <g :transform="`translate(${panX} ${panY}) scale(${zoom})`" @mousedown="startDrag" @mousemove="onDrag" @mouseup="endDrag" @mouseleave="endDrag">
                <path v-for="(e,i) in edges" :key="'e'+i" class="g-link" :d="e.d" />
                <g v-for="n in nodes" :key="n.id" class="g-node" :class="{on:selected?.id===n.id}" @click="selected={id:n.id,label:n.label,kind:n.kind}">
                  <title>{{ n.path }}</title>
                  <circle class="core" :cx="n.x" :cy="n.y" :r="n.r" :fill="n.fill" :stroke="n.stroke" />
                  <text :x="n.x" :y="n.y+n.r+18" text-anchor="middle" dominant-baseline="hanging" font-size="11" fill="#475569" style="paint-order:stroke;stroke:#fff;stroke-width:3px">{{ n.label }}</text>
                </g>
                <text v-if="!nodes.length" x="380" y="250" text-anchor="middle" font-size="13" fill="#a2a8b0">当前筛选下暂无节点</text>
              </g>
            </svg>
          </div>

          <aside class="panel">
            <h3>节点详情</h3>
            <div id="graphDetail">
              <template v-if="detail">
                <div class="gd-name">{{ detail.name }}</div>
                <span class="gd-badge">{{ detail.kind }}</span>
                <div class="gd-desc">{{ detail.desc }}</div>
                <div v-if="aiDetails.length" class="gd-res">
                  <div class="gd-res-title">大模型分析</div>
                  <div v-for="(it,i) in aiDetails" :key="i" class="gd-res-item">{{ it }}</div>
                </div>
                <div v-for="s in detail.stats" :key="s.label" class="gd-stat"><span>{{ s.label }}</span><b>{{ s.value }}</b></div>
                <div v-if="detail.items.length" class="gd-res">
                  <div class="gd-res-title">{{ detail.listTitle }}</div>
                  <div v-for="(it,i) in detail.items" :key="i" class="gd-res-item">{{ it }}</div>
                </div>
              </template>
              <div v-else class="detail-empty">点击图谱中的节点<br />查看课程 / 章节 / 知识点详情</div>
            </div>
          </aside>
        </div>
      </div>

    </main>
    <div class="toast" :class="{show:!!tip}">{{ tip }}</div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">图谱加载失败：{{ err }}</div>
    </div>
  </StudentShell>

</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore } from '@/stores/demoData'
import { eduApi } from '@/api'

const course = ref('全部'); const tip = ref('')
const err = ref('')
const genTick = ref(0)
const zoom = ref(1); const panX = ref(0); const panY = ref(0); let dragging = false; let sx = 0; let sy = 0
const startDrag = (e: MouseEvent) => { dragging = true; sx = e.clientX - panX.value; sy = e.clientY - panY.value }
const onDrag = (e: MouseEvent) => { if (dragging) { panX.value = e.clientX - sx; panY.value = e.clientY - sy } }
const endDrag = () => { dragging = false }
const onWheel = (e: WheelEvent) => { zoom.value = Math.min(1.6, Math.max(0.65, zoom.value + (e.deltaY > 0 ? -0.08 : 0.08))) }

/* 图谱架构来自 GET /edu/graph；大模型内容只在点击“生成知识图谱”后由 POST /edu/graph/generate 返回 */
const graphRaw = ref<{ id: string; name: string; type: string; chapter?: string; materials?: number }[]>([])
const graphContents = ref<Record<string, any>>({})
const graphOverview = ref('')
const applyGraph = (res: any) => {
  graphRaw.value = Array.isArray(res?.nodes) ? res.nodes : []
  graphContents.value = res?.contents?.summaries && typeof res.contents.summaries === 'object' ? res.contents.summaries : {}
  graphOverview.value = String(res?.contents?.overview || '')
}
const loadGraph = async () => {
  err.value = ''
  try {
    applyGraph(await eduApi.fetchGraph({}))
  } catch (e: any) { err.value = e?.message || '加载图谱失败' }
}
onMounted(() => { void loadGraph() })

const regen = async () => {
  selected.value = null
  zoom.value = 1; panX.value = 0; panY.value = 0
  err.value = ''
  try {
    const selectedCourse = course.value === '全部' ? null
      : graphRaw.value.find((n) => n.type === 'course' && n.name === course.value)?.id ?? null
    const res: any = await eduApi.generateGraph({ courseId: selectedCourse })
    applyGraph(res)
    genTick.value++
    const hasAi = Object.keys(graphContents.value).length > 0 || !!graphOverview.value
    tip.value = hasAi ? '知识图谱已生成，大模型内容已显示在右侧详情' : '图谱架构已生成，大模型未返回内容（请检查 Python 服务）'
  } catch (e: any) { err.value = e?.message || '生成图谱失败' }
  window.setTimeout(() => { tip.value = '' }, 3200)
}

const visibleCourses = computed(() => graphRaw.value.filter((n) => n.type === 'course' && (course.value === '全部' || n.name === course.value)))
const chaptersOf = (parentId: string) => graphRaw.value.filter((n) => n.type === 'chapter' && n.chapter === parentId)
const pointsOfCourse = (courseId: string) => {
  const chapterIds = chaptersOf(courseId).map((c) => c.id)
  return graphRaw.value.filter((n) => n.type === 'point' && chapterIds.includes(n.chapter || ''))
}

type NodeKind = '课程' | '章节' | '知识点'
interface GNode { id: string; label: string; text: string; kind: NodeKind; x: number; y: number; r: number; fill: string; stroke: string; tcolor: string; parent: string; path: string }

const STYLE: Record<NodeKind, { fill: string; stroke: string; tcolor: string; r: number }> = {
  '课程': { fill: '#eef2f7', stroke: '#94a3b8', tcolor: '#1f2937', r: 28 },
  '章节': { fill: '#fff', stroke: '#94a3b8', tcolor: '#334155', r: 22 },
  '知识点': { fill: '#fff', stroke: '#cbd5e1', tcolor: '#475569', r: 16 },
}

const matchingPoints = (chapterId: string) => graphRaw.value.filter((n) => n.type === 'point' && n.chapter === chapterId)

/* 三层布局：课程在上、章节居中、知识点在下，数据来自后端 /edu/graph */
const nodes = computed<GNode[]>(() => {
  const list: GNode[] = []
  const courses = visibleCourses.value
  if (!courses.length) return list
  const add = (kind: NodeKind, id: string, label: string, x: number, y: number, parent: string, path: string) => {
    const s = STYLE[kind]
    list.push({ id, label, text: label, kind, x, y, r: s.r, fill: s.fill, stroke: s.stroke, tcolor: s.tcolor, parent, path })
  }
  const groups = courses.map((co) => ({
    co,
    chs: chaptersOf(co.id).map((ch) => ({ ch, pts: matchingPoints(ch.id) })),
  }))
  const total = groups.reduce((n, g) => n + Math.max(1, g.chs.length), 0)
  const step = 640 / total
  let slot = 0
  groups.forEach((g) => {
    const xs: number[] = []
    const span = Math.max(1, g.chs.length)
    for (let i = 0; i < span; i++) xs.push(60 + (slot + i + 0.5) * step)
    slot += span
    const coX = xs.reduce((a, b) => a + b, 0) / xs.length
    add('课程', g.co.id, g.co.name, coX, 80, '', g.co.name)
    g.chs.forEach((c, i) => {
      const hx = xs[i]
      add('章节', c.ch.id, c.ch.name, hx, 230, g.co.id, `${g.co.name} / ${c.ch.name}`)
      c.pts.forEach((p, j) => {
        add('知识点', p.id, p.name, hx + (j - (c.pts.length - 1) / 2) * (26 + (genTick.value % 3) * 4), 380, c.ch.id, `${g.co.name} / ${c.ch.name} / ${p.name}`)
      })
    })
  })
  return list
})

const edges = computed(() => {
  const map = new Map(nodes.value.map((n) => [n.id, n]))
  return nodes.value
    .filter((n) => n.parent && map.has(n.parent))
    .map((n) => {
      const p = map.get(n.parent)!
      return { d: `M ${p.x} ${p.y} L ${n.x} ${n.y}` }
    })
})

const stats = computed(() => [
  { label: '课程', value: graphRaw.value.filter((n) => n.type === 'course').length },
  { label: '章节', value: graphRaw.value.filter((n) => n.type === 'chapter').length },
  { label: '知识点', value: graphRaw.value.filter((n) => n.type === 'point').length },
  { label: '资料', value: graphRaw.value.reduce((s, n) => s + Number(n.materials || 0), 0) },
])
const selected = ref<{ id: string; label: string; kind: NodeKind } | null>(null)
const matsOf = (cat: string) => studentStore.kb.mats.filter((m) => m.cat === cat)
const typeName = (t: string) => ({ outline: '大纲', slides: '课件', video: '视频', exam: '试卷' }[t] ?? t)

/* 大模型返回的节点内容：desc / keyPoints / studyAdvice 全部展示在节点详情里 */
const aiDetails = computed(() => {
  const s = selected.value
  if (!s) return [] as string[]
  const raw: any = graphContents.value[s.id]
  if (!raw) return [] as string[]
  const item: any = typeof raw === 'object' ? raw : { desc: String(raw) }
  const lines: string[] = []
  if (item.desc) lines.push(`描述：${item.desc}`)
  if (Array.isArray(item.keyPoints)) item.keyPoints.forEach((p: any) => lines.push(`要点：${p}`))
  if (item.studyAdvice) lines.push(`建议：${item.studyAdvice}`)
  return lines
})

/* 右侧详情：架构统计来自 /edu/graph，节点描述优先使用 Python 生成的 contents.summaries */
const detail = computed(() => {
  const s = selected.value
  if (!s) return null
  const summaryDesc = (fallback: string) => {
    const summary = graphContents.value[s.id]
    const desc = summary && typeof summary === 'object' ? summary.desc : summary
    return desc ? String(desc) : fallback
  }
  if (s.kind === '课程') {
    const node = graphRaw.value.find((n) => n.id === s.id || n.name === s.label)
    const chs = chaptersOf(node?.id || '')
    const pts = graphRaw.value.filter((n) => n.type === 'point' && chs.some((c) => c.id === n.chapter))
    return {
      name: s.label, kind: '课程',
      desc: summaryDesc(`该课程包含 ${chs.length} 个章节、${pts.length} 个知识点。`),
      stats: [{ label: '章节数', value: chs.length }, { label: '知识点数', value: pts.length }],
      listTitle: '章节列表', items: chs.map((c) => `${c.name}（${graphRaw.value.filter((n) => n.type === 'point' && n.chapter === c.id).length} 个知识点）`),
    }
  }
  if (s.kind === '章节') {
    const node = graphRaw.value.find((n) => n.id === s.id || n.name === s.label)
    const pts = graphRaw.value.filter((n) => n.type === 'point' && n.chapter === (node?.id || s.id))
    return {
      name: s.label, kind: '章节',
      desc: summaryDesc(`该章节包含 ${pts.length} 个知识点。`),
      stats: [{ label: '知识点数', value: pts.length }],
      listTitle: '知识点列表', items: pts.map((p) => `${p.name}（${p.materials || 0} 份资料）`),
    }
  }
  const node = graphRaw.value.find((n) => n.id === s.id || n.name === s.label)
  const mats = matsOf(s.label)
  return {
    name: s.label, kind: '知识点',
    desc: summaryDesc('该知识点关联的学习资料如下。'),
    stats: [{ label: '关联资料', value: node?.materials ?? mats.length }, { label: '资料类型', value: [...new Set(mats.map((m) => typeName(m.type)))].join('、') || '—' }],
    listTitle: '资料列表', items: mats.map((m) => m.name),
  }
})
</script>

<style scoped src="@/styles/student/graph.css"></style>
