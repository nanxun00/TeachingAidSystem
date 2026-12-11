<template>
  <div class="page-root">
    <header class="topbar">
      <span class="wordmark">教学辅助系统</span>
      <span class="divider"></span>
      <span class="exam-label">在线测试 · 全屏作答</span>
      <span class="spacer"></span>
      <div class="timer"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg><span id="timerText">{{ hh }}:{{ mm }}:{{ ss }}</span></div>
      <a class="exit-btn" @click="exit">退出测试</a>
    </header>

    <div id="work" class="work" :hidden="!questions.length">
      <aside class="side">
        <h3>答题卡</h3>
        <div class="hint">点击题号跳转，绿色为已作答</div>
        <div id="cardGrid" class="card-grid">
          <div v-for="(q, i) in questions" :key="q.id" class="card-num" :class="{ done: !!answers[q.id], cur: i === idx, mark: marked.includes(q.id) }" :title="`第 ${i + 1} 题`" @click="idx = i">{{ String(i + 1).padStart(2, '0') }}</div>
        </div>
        <div class="side-foot"><div class="lg"><span><i style="background:var(--ok)"></i>已答</span><span><i style="background:#fff;border:1px solid var(--line)"></i>未答</span><span><i style="background:var(--warn)"></i>标记</span></div><button id="submitBtn" style="width:100%;justify-content:center" class="btn btn-primary" @click="submit">交卷</button></div>
      </aside>

      <div class="main">
        <div class="paper-bar"><div><div class="pt" id="paperName">{{ paper?.name ?? '—' }}</div><div class="pm" id="paperMeta">{{ questions.length }} 道题 · {{ total }} 分 · 全部自动阅卷</div></div><button id="markBtn" class="btn btn-ghost btn-sm" @click="toggleMark(questions[idx]?.id ?? '')">{{ marked.includes(questions[idx]?.id ?? '') ? '取消标记' : '标记本题' }}</button></div>
        <div class="qarea">
          <div id="qwrap" class="qwrap" v-if="current">
            <div class="qstem">{{ idx + 1 }}. {{ current.stem }}</div>
            <div class="qmeta"><span>第 {{ idx + 1 }} / {{ questions.length }} 题</span><span class="tag">{{ typeName(current.type) }}</span><span class="tag" :class="'diff-' + diffKey(current.difficulty)">{{ current.difficulty }}</span><span>{{ current.point }}</span><span>{{ current.score }} 分</span></div>
            <div v-if="current.options.length" class="opts">
              <div v-for="(o, oi) in current.options" :key="oi" class="opt" :class="{ on: optionSelected(current, optionKey(oi)) }" @click="pick(current, optionKey(oi))"><span class="k">{{ optionKey(oi) }}</span><span class="v">{{ optionText(o) }}</span></div>
            </div>
            <div v-else class="blank-wrap"><input id="blankInput" v-model="answers[current.id]" class="blank-answer" placeholder="请输入答案" /></div>
            <div v-if="isMulti(current)" style="font-size:12px;color:var(--muted);margin-top:8px">可多选，再次点击取消</div>
          </div>
          <div class="qnav"><button id="prevBtn" class="btn btn-ghost" :disabled="idx === 0" @click="idx--">上一题</button><button id="nextBtn" class="btn btn-ghost" :class="{ 'btn-primary': idx === questions.length - 1 }" @click="idx >= questions.length - 1 ? submit() : idx++">{{ idx >= questions.length - 1 ? '交卷' : '下一题' }}</button></div>
        </div>
      </div>
    </div>

    <div v-if="submitErr" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ submitErr }}</div>
    <div id="empty" class="empty" :hidden="questions.length > 0"><h2>未找到试卷</h2><div>当前链接未匹配到有效试卷，请从测试中心选择试卷后重新进入。</div><div style="margin-top:16px"><a class="btn btn-primary" @click="router.push('/student/test-center')">返回测试中心</a></div></div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { studentStore, type Question } from '@/stores/demoData'
import { eduApi } from '@/api'

const route = useRoute(); const router = useRouter()
const submitErr = ref('')
const paper = ref<any>(null)
const questions = ref<Question[]>([])
onMounted(async () => {
  const pid = String(route.query.id || route.query.paperId || '')
  if (!pid) return
  try {
    const [p, qs] = await Promise.all([eduApi.getPaper(pid), eduApi.listQuestions({ size: 100 })])
    paper.value = p
    const list: any = qs
    let ids: string[] = []
    try { ids = typeof p?.ids === 'string' ? JSON.parse(p.ids) : (p?.ids || []) } catch { ids = [] }
    const all = (Array.isArray(list) ? list : (list?.list || [])).map((q: any) => ({
      ...q, options: typeof q.options === 'string' ? JSON.parse(q.options || '[]') : (q.options || []),
    }))
    questions.value = ids.length ? ids.map((id) => all.find((q: any) => String(q.id) === String(id))).filter(Boolean) as Question[] : all as Question[]
  } catch (e: any) { submitErr.value = e?.message || '加载试卷失败' }
})
const idx = ref(0)
const answers = ref<Record<string, string>>({})
const marked = ref<string[]>([])
const elapsed = ref(0)
const timer = window.setInterval(() => { elapsed.value++ }, 1000)
onUnmounted(() => window.clearInterval(timer))
const hh = computed(() => String(Math.floor(elapsed.value / 3600)).padStart(2, '0'))
const mm = computed(() => String(Math.floor(elapsed.value % 3600 / 60)).padStart(2, '0'))
const ss = computed(() => String(elapsed.value % 60).padStart(2, '0'))
const current = computed(() => questions.value[idx.value])
const total = computed(() => questions.value.reduce((s, q) => s + q.score, 0))
const typeKey = (t: string) => ({ '单选题': 'single', '多选题': 'multi', '判断题': 'judge', '填空题': 'blank', '简答题': 'blank' }[t] ?? (['single','multi','judge','blank'].includes(t) ? t : 'single'))
const typeName = (t: string) => ({ single: '单选题', multi: '多选题', judge: '判断题', blank: '简答题' }[t] ?? t)
const diffKey = (d: string) => ({ '简单': 'easy', '中等': 'medium', '困难': 'hard' }[d] ?? 'medium')
const isMulti = (q: Question) => typeKey(q.type) === 'multi'
const optionKey = (i: number) => String.fromCharCode(65 + i)
const optionText = (o: string) => String(o).replace(/^[A-Da-d][.．、:：]\s*/, '')
const optionSelected = (q: Question, k: string) => isMulti(q) ? String(answers.value[q.id] ?? '').split(',').filter(Boolean).includes(k) : String(answers.value[q.id] ?? '') === k
const pick = (q: Question, k: string) => {
  if (isMulti(q)) {
    const sel = String(answers.value[q.id] ?? '').split(',').filter(Boolean)
    const p = sel.indexOf(k)
    if (p >= 0) sel.splice(p, 1); else sel.push(k)
    answers.value[q.id] = sel.sort().join(',')
  } else answers.value[q.id] = k
}
const toggleMark = (qid: string) => { if (!qid) return; marked.value = marked.value.includes(qid) ? marked.value.filter((x) => x !== qid) : [...marked.value, qid] }
const exit = () => { if (window.confirm('确认退出测试？本次作答将不会保存。')) router.push('/student/test-center') }
const submit = async () => {
  if (!questions.value.length) return
  submitErr.value = ''
  const times: Record<string, number> = {}
  questions.value.forEach((q) => { times[q.id] = Math.max(1, Math.round(elapsed.value / Math.max(1, questions.value.length))) })
  try {
    const res: any = await eduApi.submitExam(
      { paperId: paper.value?.id ?? '', classId: (paper.value as any)?.classId ?? '', answers: answers.value, times },
      `${paper.value?.id ?? ''}-${Date.now()}`,
    )
    const rid = res?.record?.id ?? res?.recordId ?? res?.id
    router.push({ path: '/student/test-result', query: { rid } })
  } catch (e: any) {
    submitErr.value = e?.message || '交卷失败，请重试'
  }
}
</script>

<style scoped src="@/styles/student/test-take.css"></style>
