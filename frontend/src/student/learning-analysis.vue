<template>
  <StudentShell title="学情分析">
  <div class="page-root">
    <div id="wrap" class="wrap">
      <div class="sheet">
        <div class="cover">
          <div class="in">
            <div class="eyebrow">LEARNING ANALYTICS · 教学辅助系统</div>
            <h1>学情分析</h1>
            <div class="who">
              <span>分析对象 <b>本机学习者 · {{ user.name }}</b></span>
              <span>数据范围 <b>近 {{ used.length }} 次测试 / {{ objCount }} 道客观题</b></span>
              <span>生成时间 <b>{{ generatedAt }}</b></span>
            </div>
            <div class="acts">
              <button id="btnAiTop" class="btn btn-primary" @click="generate">生成分析报告</button>
              <button id="btnPrint" class="btn btn-ghost" @click="print">打印报告</button>
            </div>
          </div>
          <div class="no">REPORT NO.<b>{{ reportNo }}</b></div>
        </div>

        <div class="hero">
          <div class="bigscore">
            <div class="ring">
              <svg viewBox="0 0 150 150"><circle cx="75" cy="75" r="61" fill="none" stroke="#eef1f5" stroke-width="11" /><circle class="fg" cx="75" cy="75" r="61" fill="none" stroke="#2563eb" stroke-width="11" stroke-linecap="round" :stroke-dasharray="`${dash} 383`" /></svg>
              <div class="n"><b>{{ avgAccuracy }}</b><span>综合正确率</span></div>
            </div>
            <div class="grade">整体评级 <b>{{ grade }}</b></div>
          </div>
          <div class="metrics">
            <div class="metric"><div class="k">平均正确率</div><div class="v">{{ avgAccuracy }}<small>%</small></div><div class="d" :class="lastStep >= 0 ? 'up' : 'bad'">{{ lastStep >= 0 ? '↑ 较上次 +' : '↓ 较上次 ' }}{{ lastStep }}%</div></div>
            <div class="metric"><div class="k">累计测试</div><div class="v">{{ used.length }}<small> 次</small></div><div class="d">共 {{ objCount }} 道客观题</div></div>
            <div class="metric"><div class="k">平均单题用时</div><div class="v">{{ avgTime }}<small> 秒</small></div><div class="d">来自逐题记录</div></div>
            <div class="metric"><div class="k">薄弱知识点</div><div class="v">{{ weakCount }}<small> 个</small></div><div class="d">正确率低于 70%</div></div>
          </div>
        </div>

        <div class="body">
          <div class="notice-block">
            <div class="notice-hd"><span class="dot-b"></span>通知公告<span class="note">来自管理后台发布的最新公告</span></div>
            <div v-for="n in visibleNotices" :key="n.id" class="notice-row" @click="notice = n"><span class="n-tag" :class="noticeClass(n.type)">{{ noticeName(n.type) }}</span><b>{{ n.title }}</b><span class="meta">{{ fmtDate(n.publishTime) }}</span></div>
            <div v-if="!visibleNotices.length" class="notice-empty">暂无已发布的公告</div>
          </div>

          <div class="block">
            <div class="bh"><span class="idx">01</span><h2>学情报告</h2><span class="note">选择试卷范围后手动生成</span></div>
            <div class="ai-card">
              <div class="ai-top">
                <div class="ai-top-line"><span class="t">可分析全部试卷、指定一套，或勾选多套试卷；结论均由所选测试记录计算。</span><button id="btnAi" class="btn btn-primary" @click="generate">生成分析报告</button></div>
                <div class="scope-row"><span class="scope-label">分析范围</span><div class="seg"><button type="button" class="seg-btn" :class="{active:mode==='all'}" @click="mode='all'">全部试卷</button><button type="button" class="seg-btn" :class="{active:mode==='pick'}" @click="mode='pick'; pickerOpen=true">指定试卷</button></div><span class="scope-label" id="scopeCount">（共 {{ studentStore.records.length }} 套）</span></div>
                <div id="picker" class="picker" :hidden="mode !== 'pick'">
                  <div id="pickerBox" class="picker-box" @click="pickerOpen = !pickerOpen"><span v-for="id in selected" :key="id" class="ptag">{{ recordName(id) }}<i @click.stop="toggleRec(id)">×</i></span><span v-if="!selected.length" class="small muted">点击选择试卷（共 {{ studentStore.records.length }} 套）</span></div>
                  <div id="pickerPanel" class="picker-panel" :hidden="!pickerOpen">
                    <div class="picker-search"><input id="paperSearch" v-model="pointKw" type="text" placeholder="搜索试卷名称…" /><button type="button" id="selAll" @click="selectAll">全选</button><button type="button" id="clearSel" @click="selected=[]">清空</button></div>
                    <div id="pickerOptions" class="picker-options"><label v-for="r in pickerOptions" :key="r.id" class="popt"><input type="checkbox" :checked="selected.includes(r.id)" @change="toggleRec(r.id)" /><span>{{ r.paperName }} · {{ r.score }} 分</span><span class="date">{{ fmtDate(r.ts) }}</span></label></div>
                  </div>
                </div>
                <div id="scopeTip" class="scope-tip">当前纳入 {{ used.length }} 套试卷 / {{ objCount }} 道客观题<span v-if="mode==='pick' && !selected.length"> · 请先勾选试卷</span></div>
              </div>
              <div id="aiBody" class="ai-body">
                <div v-if="thinking" class="ai-think"><span class="orb"></span><span>正在分析所选测试记录，请稍候…</span></div>
                <div v-else-if="generated" class="ai-result"><div class="ai-lead">{{ reportText }}</div></div>
                <div v-else class="ai-empty"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v3m0 12v3M3 12h3m12 0h3" /><circle cx="12" cy="12" r="4" /><path d="m5.6 5.6 2.1 2.1m8.6 8.6 2.1 2.1m0-12.8-2.1 2.1m-8.6 8.6-2.1 2.1" /></svg><span>尚未生成分析。选择试卷范围后点击「生成分析报告」。</span></div>
              </div>
            </div>
          </div>

          <div class="block">
            <div class="bh"><span class="idx">02</span><h2>答题表现</h2><span class="note">指标来自测试记录</span></div>
            <div class="charts">
              <div class="chart">
                <h3>答题表现概览</h3><div class="note">正确率 / 最近与初期测试 / 达标知识点占比</div>
                <div class="radar-row">
                  <svg viewBox="0 0 218 206"><polygon v-for="r in [1,0.68,0.36]" :key="r" :points="radarPoints(r)" fill="none" stroke="#e8edf4" /><line v-for="(a,i) in axes" :key="i" x1="109" y1="100" :x2="109+Math.cos(a)*76" :y2="100+Math.sin(a)*76" stroke="#e8edf4" /><polygon :points="radarPoints(1,true)" fill="rgba(37,99,235,.15)" stroke="#2563eb" stroke-width="2" /><circle v-for="(p,i) in axes" :key="'c'+i" :cx="109+Math.cos(p)*76*dims[i].value/100" :cy="100+Math.sin(p)*76*dims[i].value/100" r="3.4" fill="#2563eb" /><text x="109" y="12" font-size="10" fill="#98a1af" text-anchor="middle">{{ dims[0].name }} {{ dims[0].value }}</text><text x="201" y="104" font-size="10" fill="#98a1af" text-anchor="end">{{ dims[1].name }} {{ dims[1].value }}</text><text x="109" y="198" font-size="10" fill="#98a1af" text-anchor="middle">{{ dims[2].name }} {{ dims[2].value }}</text><text x="17" y="104" font-size="10" fill="#98a1af">{{ dims[3].name }} {{ dims[3].value }}</text></svg>
                  <div class="rl"><div v-for="d in dims" :key="d.name" class="i"><div class="a"><span>{{ d.name }}</span><b>{{ d.value }}</b></div><div class="bar"><i :data-w="d.value+'%'" :style="{width:d.value+'%'}" /></div></div></div>
                </div>
              </div>
              <div class="chart trend">
                <h3>正确率趋势</h3><div class="note">近 {{ trendValues.length }} 次测试<span v-if="trendValues.length"> · {{ trendValues[0] }}% → {{ trendValues[trendValues.length-1] }}%</span></div>
                <svg viewBox="0 0 470 196" preserveAspectRatio="none">
                  <defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(37,99,235,.22)" /><stop offset="1" stop-color="rgba(37,99,235,0)" /></linearGradient></defs>
                  <g><line v-for="v in [90,75,60,45]" :key="v" x1="38" :y1="trendY(v)" x2="456" :y2="trendY(v)" stroke="#f0f2f6" /><text v-for="v in [90,75,60,45]" :key="'t'+v" x="30" :y="trendY(v)+3" font-size="10" fill="#b1b9c6" text-anchor="end">{{ v }}</text></g>
                  <path class="area" :d="trendPath" /><path class="line" :d="trendLine" />
                  <g v-for="(v,i) in trendValues" :key="i"><circle :cx="trendX(i)" :cy="trendY(v)" r="3.8" fill="#fff" stroke="#2563eb" stroke-width="2.2" /><text :x="trendX(i)" y="192" font-size="10" fill="#9aa3b1" text-anchor="middle">T{{ i+1 }}</text></g>
                </svg>
              </div>
            </div>
          </div>

          <div class="block">
            <div class="bh"><span class="idx">03</span><h2>知识点与题型</h2><span class="note">按正确率排序，低正确率优先复习</span></div>
            <div class="mastery">
              <div><h4>知识点正确率</h4><div v-for="p in pointStats" :key="p.name" class="mrow"><span class="n" :title="p.name">{{ p.name }}</span><span class="t"><i :data-w="p.pct+'%'" :style="{width:p.pct+'%',background:barColor(p.pct)}" /></span><span class="v">{{ p.pct }}%</span><span class="lv" :class="lvClass(p.pct)">{{ lvText(p.pct) }}</span></div></div>
              <div><h4>题型正确率</h4><div v-for="t in typeStats" :key="t.name" class="mrow"><span class="n" :title="t.name">{{ t.name }}</span><span class="t"><i :data-w="t.pct+'%'" :style="{width:t.pct+'%',background:barColor(t.pct)}" /></span><span class="v">{{ t.pct }}%</span><span class="lv" :class="lvClass(t.pct)">{{ lvText(t.pct) }}</span></div></div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="nd-mask" :class="{show:!!notice}" @click.self="notice=null"><div class="nd-box"><h3>{{ notice?.title }}</h3><div class="meta">{{ notice?.createUserString }} · {{ fmtTime(notice?.publishTime) }}</div><p>{{ notice?.content }}</p><div class="nd-close"><button class="btn btn-primary" @click="notice=null">关闭</button></div></div></div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
    </div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, fmtDate, fmtTime, type Notice } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const user = studentStore.currentUser
const err = ref('')
const remoteStats = ref<any>(null)
const remoteReport = ref('')
const reportFromServer = ref(false)
const mode = ref<'all' | 'pick'>('all')
const selected = ref<string[]>([])
const pickerOpen = ref(false)
const pointKw = ref('')
const notice = ref<Notice | null>(null)
const generated = ref(false)
const thinking = ref(false)
const generatedAt = ref(fmtTime(Date.now()))
const reportNo = `AR-${new Date().toISOString().slice(0,10).replace(/-/g,'')}-01`

const used = computed(() => mode.value === 'all'
  ? studentStore.records
  : studentStore.records.filter((r) => selected.value.includes(r.id)))
const pickerOptions = computed(() => studentStore.records.filter((r) => !pointKw.value || String(r.paperName || '').includes(pointKw.value)))
const recordName = (id: string) => {
  const r: any = studentStore.records.find((item) => item.id === id)
  return r ? `${r.paperName ?? '试卷'}（${r.score ?? 0}分）` : '记录'
}
const selectAll = () => { selected.value = studentStore.records.map((r) => r.id) }
const toggleRec = (id: string) => { selected.value = selected.value.includes(id) ? selected.value.filter((x) => x !== id) : [...selected.value, id] }
const generate = async () => {
  if (mode.value === 'pick' && !selected.value.length) { err.value = '请先勾选至少一套试卷'; return }
  thinking.value = true; generated.value = false; err.value = ''
  try {
    const paperIds = [...new Set(used.value.map((r) => r.paperId).filter(Boolean))]
    const res: any = await eduApi.aiAnalysis({
      scope: 'student',
      reportType: 'analysis',
      paperScope: mode.value === 'all' ? 'all' : 'papers',
      paperIds,
    })
    const full = res?.report?.full || res?.full
    if (full && String(full).trim()) { remoteReport.value = String(full); reportFromServer.value = true }
    else { reportFromServer.value = false }
    generated.value = true; generatedAt.value = fmtTime(Date.now())
  } catch (e: any) {
    err.value = e?.message || '生成失败，已使用本地规则报告'
    generated.value = true; generatedAt.value = fmtTime(Date.now()); reportFromServer.value = false
  } finally { thinking.value = false }
}
onMounted(async () => {
  try {
    await connectBackend()
    const [stats, notices] = await Promise.all([eduApi.classStats({ scope: 'student' }), eduApi.listNotices('student')])
    remoteStats.value = stats
    if (Array.isArray(notices) && notices.length) {
      const scopeName = (v: any) => Number(v) === 2 ? '教师' : Number(v) === 3 ? '学生' : '全部'
      const typeName = (v: any) => v === '公告' || v === '通知' || v === '资源更新'
        ? v : (String(v) === '2' ? '通知' : String(v) === '3' ? '资源更新' : '公告')
      studentStore.notices = notices.map((n: any) => ({
        id: String(n.id), title: n.title || '', type: typeName(n.type),
        createUserString: n.createUserString || '', noticeScope: scopeName(n.noticeScope ?? n.notice_scope ?? 1),
        status: '已发布', publishTime: Number(n.publishTime) || 0, content: n.content || '',
      })) as any
    }
  } catch (e: any) { err.value = e?.message || '加载学情数据失败' }
})
const print = () => window.print()

const items = computed(() => used.value.flatMap((r) => r.items))
const objCount = computed(() => items.value.length)
const avgAccuracy = computed(() => used.value.length ? Math.round(used.value.reduce((s, r) => s + r.accuracy, 0) / used.value.length) : 0)
const dash = computed(() => (avgAccuracy.value / 100 * 383).toFixed(2))
const grade = computed(() => avgAccuracy.value >= 85 ? '优秀' : avgAccuracy.value >= 75 ? '良好' : avgAccuracy.value >= 60 ? '及格' : '需加强')
const trendValues = computed(() => [...used.value].sort((a, b) => a.ts - b.ts).slice(-8).map((r) => r.accuracy))
const lastStep = computed(() => trendValues.value.length > 1 ? trendValues.value[trendValues.value.length - 1] - trendValues.value[trendValues.value.length - 2] : 0)
const avgTime = computed(() => used.value.length ? Math.round(used.value.reduce((s, r) => s + r.duration * 60, 0) / Math.max(1, objCount.value)) : 0)
const statsMap = (key: 'point' | 'type') => {
  const map = new Map<string, { c: number; t: number }>()
  items.value.forEach((it) => { const k = it[key]; const e = map.get(k) ?? { c: 0, t: 0 }; e.t++; if (it.correct) e.c++; map.set(k, e) })
  return [...map.entries()].map(([name, v]) => ({ name, pct: Math.round(v.c / v.t * 100) })).sort((a, b) => a.pct - b.pct)
}
const pointStats = computed(() => statsMap('point'))
const typeStats = computed(() => statsMap('type'))
const weakCount = computed(() => pointStats.value.filter((p) => p.pct < 70).length)
const reportText = computed(() => {
  if (reportFromServer.value && remoteReport.value) return remoteReport.value
  return `本次分析覆盖 ${used.value.length} 套试卷、${objCount.value} 道客观题，整体正确率 ${avgAccuracy.value}%，成绩${lastStep.value >= 0 ? '逐步提高' : '有所波动'}趋势。正确率偏低的知识点有 ${pointStats.value.filter((p) => p.pct < 70).slice(0, 4).map((p) => p.name + '（' + p.pct + '%）').join('、') || '暂无'}，建议优先复习。`
})

const dims = computed(() => {
  const sorted = [...used.value].sort((a, b) => a.ts - b.ts)
  const first = sorted[0]?.accuracy ?? avgAccuracy.value
  const last = sorted[sorted.length - 1]?.accuracy ?? avgAccuracy.value
  return [
    { name: '正确率', value: avgAccuracy.value }, { name: '最近测试', value: last },
    { name: '初期测试', value: first }, { name: '达标知识点', value: pointStats.value.length ? Math.round(pointStats.value.filter((p) => p.pct >= 70).length / pointStats.value.length * 100) : 0 },
  ]
})
const axes = [-Math.PI / 2, 0, Math.PI / 2, Math.PI]
const radarPoints = (scale: number, real = false) => axes.map((a, i) => { const v = real ? dims.value[i].value / 100 : scale; return `${(109 + Math.cos(a) * 76 * v).toFixed(1)},${(100 + Math.sin(a) * 76 * v).toFixed(1)}` }).join(' ')
const trendX = (i: number) => 38 + i * (418 / Math.max(1, trendValues.value.length - 1))
const trendY = (v: number) => 18 + (100 - v) / 55 * 152
const trendLine = computed(() => trendValues.value.length
  ? trendValues.value.map((v, i) => `${i ? 'L' : 'M'}${trendX(i).toFixed(1)},${trendY(v).toFixed(1)}`).join(' ')
  : '')
const trendPath = computed(() => trendValues.value.length
  ? `${trendLine.value} L${trendX(trendValues.value.length - 1).toFixed(1)},170 L38,170 Z`
  : '')
const lvClass = (pct: number) => pct >= 80 ? 'g' : pct >= 60 ? 'y' : 'r'
const lvText = (pct: number) => pct >= 80 ? '掌握' : pct >= 60 ? '一般' : '薄弱'
const barColor = (pct: number) => pct >= 80 ? '#0e9f8a' : pct >= 60 ? '#2563eb' : '#d0524a'

const visibleNotices = computed(() => studentStore.notices.filter((n) => n.status === '已发布' && (n.noticeScope === '全部' || n.noticeScope === '学生')).slice(0, 5))
const noticeName = (type: string) => ({ '公告': '教学通知', '通知': '系统公告' }[type] ?? '公告')
const noticeClass = (type: string) => ({ '公告': 'blue', '通知': 'purple' }[type] ?? 'gray')
</script>

<style scoped src="@/styles/student/learning-analysis.css"></style>
