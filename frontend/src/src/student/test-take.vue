<template>
  <StudentShell title="在线答题">
    <div class="page-head"><div><div class="page-title">{{ paper?.name ?? '在线答题' }}</div><div class="page-sub">共 {{ questions.length }} 题 · 倒计时 {{ mm }}:{{ ss }}</div></div><div class="row"><span class="tag" :class="time<60?'tag-red':'tag-blue'">剩余 {{ mm }}:{{ ss }}</span><button class="btn btn-primary" @click="submit">交卷</button></div></div>
    <div class="take-layout">
      <div>
        <div v-for="(q,i) in questions" :key="q.id" class="card qcard" :class="{current:i===idx}" @click="idx=i">
          <div class="row" style="justify-content:space-between"><div class="small strong">{{ i+1 }}. {{ q.stem }}</div><span class="tag">{{ q.type }} · {{ q.score }}分</span></div>
          <div v-for="(o,j) in q.options" :key="j" class="opt" :class="{picked:answers[q.id]===o.split('.')[0]}" @click.stop="pick(q.id, o.split('.')[0])"><span class="opt-key">{{ o.split('.')[0] }}</span>{{ o }}</div>
          <textarea v-if="q.options.length===0" v-model="answers[q.id]" class="textarea" style="margin-top:10px" placeholder="请输入答案"></textarea>
          <div class="row" style="margin-top:8px"><button class="btn btn-sm" :class="marked.includes(q.id)?'btn-primary':''" @click.stop="toggleMark(q.id)">{{ marked.includes(q.id)?'已标记':'标记本题' }}</button><span class="spacer"></span><span class="small muted">{{ q.point }}</span></div>
        </div>
        <div v-if="!questions.length" class="card empty"><div class="big">📝</div>该试卷暂无题目，请返回测试中心选择其他试卷</div>
        <div class="row" style="margin-top:14px"><button class="btn" :disabled="idx<=0" @click="idx--">上一题</button><button class="btn" :disabled="idx>=questions.length-1" @click="idx++">下一题</button></div>
      </div>
      <div class="card" style="position:sticky;top:84px">
        <div class="card-head"><span class="card-title">答题卡</span><span class="small muted">{{ answered }} / {{ questions.length }}</span></div>
        <div class="card-body">
          <div class="cards"><button v-for="(q,i) in questions" :key="q.id" class="card-btn" :class="{done:!!answers[q.id],mark:marked.includes(q.id),cur:i===idx}" @click="idx=i;scrollToCard(i)">{{ i+1 }}</button></div>
          <div class="small muted" style="margin-top:14px">已答 {{ answered }} 题，标记 {{ marked.length }} 题</div>
          <button class="btn btn-primary" style="width:100%;margin-top:14px" @click="submit">交卷</button>
        </div>
      </div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, type Question } from '@/stores/demoData'

const route = useRoute(); const router = useRouter()
const paper = computed(() => studentStore.papers.find((p) => p.id === route.query.id) ?? studentStore.papers[0])
const questions = computed<Question[]>(() => studentStore.questions.filter((q) => paper.value?.ids.includes(q.id)))
const idx = ref(0)
const answers = ref<Record<string, string>>({})
const marked = ref<string[]>([])
const time = ref(questions.value.length * 120)
const mm = computed(() => String(Math.floor(time.value / 60)).padStart(2, '0'))
const ss = computed(() => String(time.value % 60).padStart(2, '0'))
const timer = window.setInterval(() => { if (time.value > 0) time.value-- }, 1000)
onUnmounted(() => window.clearInterval(timer))
const answered = computed(() => Object.values(answers.value).filter(Boolean).length)
const pick = (qid: string, key: string) => { answers.value[qid] = key }
const toggleMark = (qid: string) => { marked.value = marked.value.includes(qid) ? marked.value.filter((x) => x !== qid) : [...marked.value, qid] }
const scrollToCard = (i: number) => { document.querySelectorAll('.qcard')[i]?.scrollIntoView({ behavior: 'smooth', block: 'center' }) }
const tip = ref('')
const submit = () => {
  const items = questions.value.map((q) => {
    const ans = answers.value[q.id] ?? ''
    const correct = q.options.length ? ans === q.answer : false
    return { qid: q.id, type: q.type, point: q.point, correct, answer: ans, score: correct ? q.score : 0 }
  })
  const score = items.reduce((s, it) => s + it.score, 0)
  const total = questions.value.reduce((s, q) => s + q.score, 0)
  const rec = { id: uid(), studentId: 'c1-s1', studentName: studentStore.currentUser.name, paperId: paper.value?.id ?? '', paperName: paper.value?.name ?? '测试', ts: Date.now(), score, total, accuracy: total ? Math.round(score / total * 100) : 0, duration: Math.max(1, Math.round((questions.value.length * 120 - time.value) / 60)), items }
  studentStore.records.unshift(rec)
  router.push({ path: '/student/test-result.html', query: { rid: rec.id } })
}
</script>

<style scoped>
.take-layout { display: grid; grid-template-columns: 1fr 260px; gap: 16px; align-items: start; }
.qcard { padding: 16px; margin-bottom: 12px; cursor: pointer; }
.qcard.current { border-color: #a78bfa; }
.opt { padding: 8px 12px; margin-top: 8px; border: 1px solid var(--line); border-radius: 8px; cursor: pointer; font-size: 13px; }
.opt:hover { border-color: #a78bfa; } .opt.picked { background: #f5f3ff; border-color: #a78bfa; }
.opt-key { display: inline-block; width: 22px; font-weight: 700; }
.cards { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }
.card-btn { height: 36px; border: 1px solid var(--line); border-radius: 8px; background: #fff; cursor: pointer; }
.card-btn.done { background: #ede9fe; border-color: #a78bfa; } .card-btn.mark { border-color: #f59e0b; color: #d97706; } .card-btn.cur { outline: 2px solid #a78bfa; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .take-layout { grid-template-columns: 1fr; } }
</style>
