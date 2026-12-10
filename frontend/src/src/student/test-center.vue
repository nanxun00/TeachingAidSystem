<template>
  <StudentShell title="测试中心">
    <div class="page-head"><div><div class="page-title">测试中心</div><div class="page-sub">选择试卷开始测试，成绩即时记录</div></div></div>
    <div class="grid g4" style="margin-bottom:16px"><div v-for="s in stats" :key="s.label" class="card stat"><div class="label">{{ s.label }}</div><div class="num">{{ s.value }}</div></div></div>

    <div class="card" style="margin-bottom:16px"><div class="card-head"><span class="card-title">可用试卷</span><span class="small muted">{{ studentStore.papers.length }} 套</span></div><div class="card-body">
      <div class="papers">
        <div v-for="p in studentStore.papers" :key="p.id" class="paper-card" @click="start(p.id)">
          <div class="row" style="justify-content:space-between"><span class="tag tag-purple">{{ p.subject }}</span><span class="small muted">{{ fmtDate(p.date) }}</span></div>
          <h3>{{ p.name }}</h3>
          <div class="small muted">{{ p.ids.length }} 道题 · 约 {{ p.ids.length * 2 }} 分钟</div>
          <button class="btn btn-primary btn-sm" style="margin-top:14px;width:100%" @click.stop="start(p.id)">进入答题</button>
        </div>
      </div>
      <div v-if="!studentStore.papers.length" class="empty"><div class="big">📝</div>暂无可用试卷，请先到题库或智能组卷创建</div>
    </div></div>

    <div class="card"><div class="card-head"><span class="card-title">测试记录</span></div><div class="table-wrap"><table><thead><tr><th>试卷</th><th>得分</th><th>正确率</th><th>用时</th><th>时间</th><th>操作</th></tr></thead><tbody>
      <tr v-for="r in studentStore.records" :key="r.id"><td>{{ r.paperName }}</td><td><b>{{ r.score }}</b> / {{ r.total }}</td><td><span class="tag" :class="r.accuracy>=80?'tag-green':'tag-orange'">{{ r.accuracy }}%</span></td><td>{{ r.duration }} 分钟</td><td>{{ fmtDate(r.ts) }}</td><td><a @click="result(r.id)">查看结果</a><a class="danger" @click="remove(r.id)">删除</a></td></tr>
    </tbody></table></div><div v-if="!studentStore.records.length" class="empty">暂无测试记录</div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, fmtDate } from '@/stores/demoData'

const router = useRouter(); const tip = ref('')
const stats = computed(() => [
  { label: '可用试卷', value: studentStore.papers.length }, { label: '已完成测试', value: studentStore.records.length },
  { label: '平均得分', value: Math.round(studentStore.records.reduce((s, r) => s + r.score, 0) / Math.max(1, studentStore.records.length)) },
  { label: '平均正确率', value: Math.round(studentStore.records.reduce((s, r) => s + r.accuracy, 0) / Math.max(1, studentStore.records.length)) + '%' },
])
const start = (id: string) => router.push({ path: '/student/test-take.html', query: { id } })
const result = (id: string) => router.push({ path: '/student/test-result.html', query: { rid: id } })
const remove = (id: string) => { studentStore.records = studentStore.records.filter((r) => r.id !== id) }
</script>

<style scoped>
.papers { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 14px; }
.paper-card { border: 1px solid var(--line); border-radius: 10px; padding: 15px; cursor: pointer; }
.paper-card:hover { border-color: #a78bfa; box-shadow: var(--shadow); }
.paper-card h3 { font-size: 15px; margin: 10px 0 4px; color: var(--ink); }
td a { margin-right: 12px; }
.danger { color: var(--danger); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
</style>
