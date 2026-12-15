<template>
  <StudentShell title="AI 学情报告">
    <div class="page-head"><div><div class="page-title">AI 学情分析报告</div><div class="page-sub">演示样例 · 完整版可在"学情分析"中基于真实数据生成</div></div><div class="row"><button class="btn" @click="print">打印报告</button><button class="btn btn-primary" @click="tip='报告已重新生成（演示）'">重新生成</button></div></div>

    <div class="report">
      <div class="cover"><div class="badge">AI LEARNING REPORT</div><h1>学情分析报告</h1><p>教学辅助系统 · 智能诊断演示</p><div class="small">报告编号：DEMO-2026-001 · 学生：李华</div></div>

      <div class="card section"><div class="card-body"><div class="score-wrap">
        <div class="ring" :style="{background:'conic-gradient(#6d28d9 78%, #ede9fe 78%)'}"><div class="hole"><b>78</b><span>综合学情指数</span></div></div>
        <div class="grid g2" style="flex:1"><div v-for="s in indicators" :key="s.label" class="stat"><div class="label">{{ s.label }}</div><div class="num" :style="{color:s.color}">{{ s.value }}</div></div></div>
      </div></div></div>

      <div class="card section"><div class="card-head"><span class="card-title">01 AI 综合诊断</span></div><div class="card-body"><p>该同学本学期学习态度端正，知识点覆盖较全面。数据结构基础概念掌握扎实，但在<strong>链表操作</strong>与<strong>传输层协议</strong>方面存在明显短板；主观题表达完整性有待提高。建议按下方三阶段路径开展针对性学习。</p></div></div>

      <div class="grid g2">
        <div class="card"><div class="card-head"><span class="card-title">02 四维能力画像</span></div><div class="card-body"><svg viewBox="0 0 300 260" style="width:100%">
          <polygon v-for="r in [1,0.75,0.5,0.25]" :key="r" :points="poly(r)" fill="none" stroke="#e2e8f0" />
          <line v-for="(a,i) in axes" :key="i" x1="150" y1="130" :x2="150+Math.cos(a)*100" :y2="130+Math.sin(a)*100" stroke="#e2e8f0" />
          <polygon :points="poly(1,true)" fill="rgba(109,40,217,.2)" stroke="#6d28d9" stroke-width="2" />
          <text v-for="(d,i) in dims" :key="d.name" :x="150+Math.cos(axes[i])*128" :y="130+Math.sin(axes[i])*128+4" text-anchor="middle" font-size="11" fill="#475569">{{ d.name }}</text>
        </svg></div></div>
        <div class="card"><div class="card-head"><span class="card-title">正确率趋势</span></div><div class="card-body"><svg viewBox="0 0 420 220" style="width:100%">
          <line v-for="y in [20,70,120,170]" :key="y" x1="30" :y1="y" x2="410" :y2="y" stroke="#e2e8f0" />
          <polyline points="40,90 130,70 220,55 310,68 400,40" fill="none" stroke="#6d28d9" stroke-width="2.5" />
          <circle v-for="p in [[40,90],[130,70],[220,55],[310,68],[400,40]]" :key="p[0]" :cx="p[0]" :cy="p[1]" r="4" fill="#6d28d9" />
        </svg></div></div>
      </div>

      <div class="card section"><div class="card-head"><span class="card-title">03 知识点与题型掌握度</span></div><div class="card-body"><div class="grid g2">
        <div><div v-for="p in points" :key="p.name" class="bar-row"><span style="width:140px" class="small">{{ p.name }}</span><div class="bar-track" style="flex:1"><div class="bar-fill" :style="{width:p.v+'%',background:p.v>=80?'#16a34a':p.v>=60?'#d97706':'#dc2626'}"></div></div><b class="small">{{ p.v }}%</b></div></div>
        <div><div v-for="p in types" :key="p.name" class="bar-row"><span style="width:100px" class="small">{{ p.name }}</span><div class="bar-track" style="flex:1"><div class="bar-fill" :style="{width:p.v+'%',background:'#6d28d9'}"></div></div><b class="small">{{ p.v }}%</b></div></div>
      </div></div></div>

      <div class="card section"><div class="card-head"><span class="card-title">04 三阶段学习路径</span></div><div class="card-body"><div class="path">
        <div v-for="(s,i) in paths" :key="s.t" class="step"><div class="step-no">{{ i+1 }}</div><div><b>{{ s.t }}</b><p class="small muted">{{ s.d }}</p></div></div>
      </div></div></div>

      <div class="ending">本报告由教学辅助系统 AI 引擎自动生成，仅供学习参考。</div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
const print = () => window.print()
const tip = ref('')
const indicators = [
  { label: '知识掌握度', value: '82%', color: '#16a34a' }, { label: '答题正确率', value: '78%', color: '#2563eb' },
  { label: '学习活跃度', value: '91%', color: '#7c3aed' }, { label: '进步幅度', value: '+12%', color: '#d97706' },
]
const dims = ['概念理解', '应用能力', '分析能力', '综合表达']
const dimVals = [88, 72, 65, 79]
const axes = [-Math.PI / 2, 0, Math.PI / 2, Math.PI]
const poly = (r: number, real = false) => axes.map((a, i) => { const v = real ? dimVals[i] / 100 : r; return `${150+Math.cos(a)*100*v},${130+Math.sin(a)*100*v}` }).join(' ')
const points = [{ name: '数据结构基本概念', v: 90 }, { name: '顺序表与链表', v: 58 }, { name: '栈的应用', v: 76 }, { name: 'TCP 与 UDP', v: 62 }, { name: '常见分布', v: 84 }]
const types = [{ name: '单选题', v: 86 }, { name: '判断题', v: 78 }, { name: '简答题', v: 64 }]
const paths = [
  { t: '第一阶段 · 查漏补缺（1-2 周）', d: '重点复习顺序表与链表、TCP 协议相关知识，观看知识库对应视频。' },
  { t: '第二阶段 · 专项训练（3-4 周）', d: '使用智能组卷生成专项练习，每题完成后查看解析并整理错题。' },
  { t: '第三阶段 · 综合提升（持续）', d: '每周完成一套综合模拟卷，关注正确率趋势变化。' },
]
</script>

<style scoped>
.report { max-width: 1000px; margin: 0 auto; }
.cover { text-align: center; padding: 36px 20px; margin-bottom: 16px; border-radius: 14px; color: #fff; background: linear-gradient(130deg, #5b21b6, #4338ca 55%, #1d4ed8); }
.cover h1 { font-size: 30px; margin: 10px 0 6px; } .badge { display: inline-block; padding: 4px 12px; border-radius: 99px; background: rgba(255,255,255,.16); font-size: 12px; }
.section { margin-bottom: 16px; }
.score-wrap { display: flex; align-items: center; gap: 30px; }
.ring { width: 150px; height: 150px; border-radius: 50%; display: grid; place-items: center; flex: none; }
.hole { width: 104px; height: 104px; border-radius: 50%; background: #fff; display: grid; place-content: center; text-align: center; } .hole b { font-size: 30px; color: var(--ink); } .hole span { font-size: 11px; color: var(--ink-3); }
.bar-row { display: flex; align-items: center; gap: 10px; margin: 9px 0; }
.path { display: flex; flex-direction: column; gap: 14px; }
.step { display: flex; gap: 14px; padding: 12px 14px; background: #f8fafc; border-radius: 10px; }
.step-no { width: 30px; height: 30px; flex: none; border-radius: 50%; background: #6d28d9; color: #fff; display: grid; place-items: center; font-weight: 700; }
.ending { text-align: center; color: var(--ink-3); font-size: 12px; padding: 20px; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media print { .topbar, .page-head { display: none !important; } }
</style>
