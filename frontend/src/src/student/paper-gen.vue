<template>
  <StudentShell title="智能组卷">
    <div class="page-head"><div><div class="page-title">智能组卷</div><div class="page-sub">用自然语言描述需求，AI 帮您从题库中筛选题目</div></div><div class="row"><button class="btn btn-primary" @click="generate">AI 组卷</button><button class="btn" @click="savePaper">保存试卷</button><button class="btn" @click="printPaper">导出打印</button></div></div>

    <div class="gen-layout">
      <div>
        <div class="card">
          <div class="card-head"><div class="tabs" style="margin:0;border:none"><span class="tab" :class="{active:view==='ai'}" @click="view='ai'">AI 组卷</span><span class="tab" :class="{active:view==='search'}" @click="view='search'">检索组卷</span></div></div>
          <div class="card-body">
            <template v-if="view==='ai'">
              <div class="chat">
                <div class="msg bot">您好！请告诉我您想要的试卷，例如："生成一份数据结构期中模拟卷，10 道题，难度中等，以单选题为主。"</div>
                <div v-for="(m,i) in chat" :key="i" class="msg" :class="m.role">{{ m.text }}</div>
              </div>
              <div class="field" style="margin-top:12px"><div class="row"><input v-model="requirement" class="input" style="flex:1" placeholder="输入组卷需求，回车发送" @keyup.enter="sendReq" /><button class="btn btn-primary" @click="sendReq">发送</button></div></div>
            </template>
            <template v-else>
              <div class="row"><input v-model="kw" class="input" style="flex:1" placeholder="搜索题干 / 知识点" /><select v-model="typeFilter" class="select" style="width:130px"><option value="全部">全部题型</option><option>单选题</option><option>简答题</option><option>判断题</option></select></div>
              <div class="search-list">
                <div v-for="q in searchResults" :key="q.id" class="srow"><div class="small">{{ q.stem }}</div><div class="row"><span class="tag tag-purple">{{ q.type }}</span><span class="small muted">{{ q.point }}</span><span class="spacer"></span><button class="btn btn-sm" @click="addToPaper(q)">加入试卷</button></div></div>
                <div v-if="!searchResults.length" class="empty">没有匹配的题目</div>
              </div>
            </template>
          </div>
        </div>
        <div class="card" style="margin-top:16px"><div class="card-head"><span class="card-title">我的试卷 ({{ studentStore.papers.length }})</span><button class="btn btn-sm" @click="newPaper">+ 新建</button></div><div class="card-body">
          <div v-for="p in studentStore.papers" :key="p.id" class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--line)"><span>{{ p.name }} <span class="small muted">({{ p.ids.length }} 题)</span></span><button class="btn btn-sm" @click="loadPaper(p)">查看</button></div>
          <div v-if="!studentStore.papers.length" class="small muted">暂无已保存试卷</div>
        </div></div>
      </div>

      <div class="card">
        <div class="card-head"><span class="card-title">当前试卷预览</span><span class="small muted">{{ current.length }} 题 · {{ totalScore }} 分</span></div>
        <div class="card-body">
          <div v-for="(q,i) in current" :key="q.id" class="pq">
            <div class="small strong">{{ i+1 }}. {{ q.stem }}</div>
            <div class="small muted">{{ q.type }} · {{ q.point }} · {{ q.score }} 分</div>
            <div class="row" style="justify-content:flex-end"><a class="danger" @click="removeFromPaper(q.id)">移除</a></div>
          </div>
          <div v-if="!current.length" class="empty"><div class="big">📝</div>还没有选入题目</div>
          <div class="row" style="margin-top:12px"><button class="btn btn-sm" @click="current=[]">清空已选</button></div>
        </div>
      </div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, type Question } from '@/stores/demoData'

const view = ref<'ai' | 'search'>('ai')
const chat = ref<{ role: string; text: string }[]>([])
const requirement = ref('')
const kw = ref(''); const typeFilter = ref('全部'); const tip = ref('')
const current = ref<Question[]>([])
const totalScore = computed(() => current.value.reduce((s, q) => s + q.score, 0))
const searchResults = computed(() => studentStore.questions.filter((q) => (typeFilter.value === '全部' || q.type === typeFilter.value) && (!kw.value || q.stem.includes(kw.value) || q.point.includes(kw.value))))
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }

const sendReq = () => {
  if (!requirement.value.trim()) return
  chat.value.push({ role: 'user', text: requirement.value })
  requirement.value = ''
  window.setTimeout(() => generate(), 300)
}
const generate = () => {
  const req = requirement.value || chat.value.filter((m) => m.role === 'user').at(-1)?.text || '生成一份综合测试卷'
  const countMatch = req.match(/(\d+)\s*道/)
  const count = countMatch ? Math.min(10, Number(countMatch[1])) : 5
  const point = studentStore.kb.cats.find((c) => req.includes(c.name))?.name
  let picked = studentStore.questions.filter((q) => !point || q.point === point)
  if (picked.length < count) picked = studentStore.questions
  current.value = [...picked].slice(0, count)
  chat.value.push({ role: 'bot', text: `已根据需求为您生成 ${current.value.length} 道题${point ? '（知识点：' + point + '）' : ''}，可在右侧预览或继续调整。` })
  requirement.value = ''
  toast('AI 组卷完成')
}
const addToPaper = (q: Question) => { if (!current.value.some((x) => x.id === q.id)) current.value.push(q); toast('已加入试卷') }
const removeFromPaper = (id: string) => { current.value = current.value.filter((q) => q.id !== id) }
const newPaper = () => { current.value = []; chat.value = []; toast('已新建空白试卷') }
const paperName = ref('我的智能试卷')
const savePaper = () => {
  if (!current.value.length) return toast('请先选入题目')
  studentStore.papers.push({ id: uid(), classId: 'c1', name: paperName.value, subject: 'AI 组卷', date: Date.now(), ids: current.value.map((q) => q.id) })
  toast('试卷已保存')
}
const loadPaper = (p: { name: string; ids: string[] }) => { current.value = studentStore.questions.filter((q) => p.ids.includes(q.id)); paperName.value = p.name; toast('已载入试卷') }
const printPaper = () => {
  const html = current.value.map((q, i) => `<div style="margin:12px 0"><b>${i + 1}. ${q.stem}</b>${q.options.map((o) => `<div>${o}</div>`).join('')}</div>`).join('')
  const w = window.open('', '_blank')
  if (w) { w.document.write(`<html><body style="font-family:Microsoft YaHei;padding:30px"><h2>${paperName.value}</h2>${html}<script>window.onload=()=>window.print()<\/script></body></html>`); w.document.close() }
}
</script>

<style scoped>
.gen-layout { display: grid; grid-template-columns: 1fr 380px; gap: 16px; align-items: start; }
.chat { max-height: 260px; overflow-y: auto; background: #f8fafc; border-radius: 10px; padding: 12px; }
.msg { margin: 8px 0; padding: 9px 12px; border-radius: 10px; max-width: 88%; font-size: 13px; background: #eff6ff; }
.msg.user { margin-left: auto; background: #ede9fe; }
.msg.bot { background: #f1f5f9; }
.search-list { max-height: 340px; overflow-y: auto; margin-top: 12px; }
.srow { padding: 9px 0; border-bottom: 1px solid var(--line); }
.pq { padding: 10px 0; border-bottom: 1px solid var(--line); }
.danger { color: var(--danger); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .gen-layout { grid-template-columns: 1fr; } }
</style>
