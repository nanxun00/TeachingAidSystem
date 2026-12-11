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
  </AdminShell>
</template>

<script setup lang="ts">
import AdminShell from '@/components/AdminShell.vue'

interface Slice { name: string; value: number; color: string }
const stats = [
  { label: '累计访问次数', value: '128,460', trend: '↑ 12.4%', color: '#16a34a' },
  { label: '独立访客 IP', value: '9,832', trend: '↑ 5.1%', color: '#2563eb' },
  { label: '知识库资料', value: '1,264', trend: '↑ 32 本周', color: '#7c3aed' },
  { label: '累计测试人次', value: '5,709', trend: '↑ 8.7%', color: '#d97706' },
]
const regions = [
  { name: '广东', count: 4218, pct: 100 }, { name: '北京', count: 3560, pct: 84 },
  { name: '上海', count: 2984, pct: 71 }, { name: '江苏', count: 2310, pct: 55 },
  { name: '浙江', count: 1988, pct: 47 }, { name: '湖北', count: 1502, pct: 36 },
  { name: '四川', count: 1180, pct: 28 },
]
const hours = [
  { t: '0', v: 12, n: 156 }, { t: '2', v: 6, n: 78 }, { t: '4', v: 4, n: 52 },
  { t: '6', v: 14, n: 181 }, { t: '8', v: 46, n: 598 }, { t: '10', v: 78, n: 1014 },
  { t: '12', v: 58, n: 754 }, { t: '14', v: 72, n: 936 }, { t: '16', v: 90, n: 1170 },
  { t: '18', v: 66, n: 858 }, { t: '20', v: 52, n: 676 }, { t: '22', v: 28, n: 364 },
]
const terminals: Slice[] = [
  { name: '桌面端', value: 68, color: '#3b82f6' }, { name: '移动端', value: 27, color: '#8b5cf6' }, { name: '平板', value: 5, color: '#94a3b8' },
]
const browsers: Slice[] = [
  { name: 'Chrome', value: 54, color: '#3b82f6' }, { name: 'Edge', value: 26, color: '#06b6d4' },
  { name: 'Firefox', value: 11, color: '#f59e0b' }, { name: '其他', value: 9, color: '#cbd5e1' },
]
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
