<template>
  <AdminShell title="数据分析">
    <div class="page-head"><div><div class="page-title">数据分析</div><div class="page-sub">系统访问与教学数据统计概览</div></div></div>

    <div class="grid g4" style="margin-bottom:16px">
      <div v-for="s in stats" :key="s.label" class="card stat">
        <div class="label">{{ s.label }}</div><div class="num">{{ s.value }}</div>
        <div class="trend" :style="{ color: s.color }">{{ s.trend }}</div>
      </div>
    </div>

    <div class="grid g2">
      <div class="card">
        <div class="card-head"><span class="card-title">地理位置 Top 7</span><span class="tag">中国</span></div>
        <div class="card-body">
          <div v-for="r in regions" :key="r.name" class="bar-row">
            <span class="bar-name">{{ r.name }}</span>
            <div class="bar-track" style="flex:1"><div class="bar-fill" :style="{ width: r.pct + '%' }"></div></div>
            <span class="bar-val">{{ r.count }}</span>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">访问时段分布</span></div>
        <div class="card-body">
          <div class="chart">
            <div v-for="h in hours" :key="h.t" class="col">
              <div class="bar" :style="{ height: h.v + '%' }" :title="h.t + ':00 · ' + h.n + ' 次'"></div>
              <span>{{ h.t }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="grid g2" style="margin-top:16px">
      <div class="card">
        <div class="card-head"><span class="card-title">访问终端</span></div>
        <div class="card-body donut-wrap">
          <div class="donut" :style="{ background: pie(terminals) }"><div class="hole">终端</div></div>
          <div class="legend">
            <div v-for="t in terminals" :key="t.name" class="row" style="justify-content:space-between">
              <span><i :style="{ background: t.color }"></i> {{ t.name }}</span><b>{{ t.value }}%</b>
            </div>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">浏览器占比</span></div>
        <div class="card-body donut-wrap">
          <div class="donut" :style="{ background: pie(browsers) }"><div class="hole">浏览器</div></div>
          <div class="legend">
            <div v-for="t in browsers" :key="t.name" class="row" style="justify-content:space-between">
              <span><i :style="{ background: t.color }"></i> {{ t.name }}</span><b>{{ t.value }}%</b>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { systemApi } from '@/api'

interface Slice { name: string; value: number; color: string }
const stats = ref([
  { label: '累计访问次数', value: '0', trend: '—', color: '#16a34a' },
  { label: '独立访客 IP', value: '0', trend: '—', color: '#2563eb' },
  { label: '热门模块访问', value: '0', trend: '—', color: '#7c3aed' },
  { label: '今日访问', value: '0', trend: '—', color: '#d97706' },
])
const regions = ref<{ name: string; count: number; pct: number }[]>([])
const hours = ref<{ t: string; v: number; n: number }[]>([])
const terminals = ref<Slice[]>([])
const browsers = ref<Slice[]>([])
const err = ref('')
const colors = ['#3b82f6', '#8b5cf6', '#f59e0b', '#06b6d4', '#10b981', '#94a3b8']
const asArray = (v: any): any[] => Array.isArray(v) ? v : []
const toSlices = (arr: any[]): Slice[] => {
  const total = arr.reduce((s, x) => s + Number(x.value || 0), 0) || 1
  return arr.slice(0, 6).map((x, i) => ({ name: x.name || '其他', value: Math.round(Number(x.value || 0) / total * 100), color: colors[i % colors.length] }))
}
onMounted(async () => {
  try {
    const [pv, ip, geo, os, browser, timeslot, module] = await Promise.all([
      systemApi.dashboardPv(30), systemApi.dashboardIp(30), systemApi.dashboardGeo(),
      systemApi.dashboardOs(), systemApi.dashboardBrowser(), systemApi.dashboardTimeslot(), systemApi.dashboardModule(),
    ])
    const pvD: any = pv || {}, ipD: any = ip || {}
    stats.value = [
      { label: '累计访问次数', value: String(pvD.total ?? 0), trend: `↑ ${pvD.growth ?? 0}%`, color: '#16a34a' },
      { label: '独立访客 IP', value: String(ipD.total ?? 0), trend: `↑ ${ipD.growth ?? 0}%`, color: '#2563eb' },
      { label: '热门模块访问', value: String(asArray(module).reduce((s, x) => s + Number(x.value || 0), 0)), trend: '实时', color: '#7c3aed' },
      { label: '今日访问', value: String(pvD.today ?? 0), trend: '今日', color: '#d97706' },
    ]
    const geoAll = asArray(geo).map((x) => ({ name: String(x.name || ''), value: Number(x.value || 0) }))
    const geoArr = [...geoAll].sort((a, b) => b.value - a.value).slice(0, 7)
    const max = Math.max(1, ...geoArr.map((x) => x.value))
    regions.value = geoArr.map((x) => ({ name: x.name.replace(/[省市自治区]/g, '').slice(0, 4), count: x.value, pct: Math.round(x.value / max * 100) }))
    hours.value = asArray(timeslot).filter((x) => /^\d{2}:00$/.test(String(x.name))).map((x) => {
      const n = Number(x.value || 0)
      return { t: String(x.name).slice(0, 2), v: Math.min(100, Math.round(n / Math.max(1, Math.max(...asArray(timeslot).map((y) => Number(y.value || 0)))) * 100)), n }
    })
    terminals.value = toSlices(asArray(os))
    browsers.value = toSlices(asArray(browser))
  } catch (e: any) { err.value = e?.message || '加载分析数据失败' }
})
const pie = (items: Slice[]) => {
  let acc = 0
  const parts = items.map((it) => {
    const start = acc; acc += it.value
    return `${it.color} ${start}% ${acc}%`
  })
  return `conic-gradient(${parts.join(', ')})`
}
</script>

<style scoped>
.bar-row { display: flex; align-items: center; gap: 10px; margin: 12px 0; }
.bar-name { width: 40px; font-size: 13px; }
.bar-val { width: 44px; text-align: right; font-size: 12px; color: var(--ink-3); }
.chart { height: 210px; display: flex; align-items: flex-end; gap: 10px; padding-top: 10px; border-bottom: 1px solid var(--line); }
.col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; gap: 6px; }
.col .bar { width: 70%; max-width: 26px; border-radius: 5px 5px 0 0; background: linear-gradient(180deg, #60a5fa, #2563eb); }
.col span { font-size: 11px; color: var(--ink-3); }
.donut-wrap { display: flex; align-items: center; gap: 28px; }
.donut { width: 150px; height: 150px; border-radius: 50%; display: grid; place-items: center; flex: none; }
.hole { width: 96px; height: 96px; border-radius: 50%; background: #fff; display: grid; place-items: center; color: var(--ink-3); font-size: 13px; }
.legend { flex: 1; }
.legend .row { padding: 4px 0; font-size: 13px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; }
</style>
