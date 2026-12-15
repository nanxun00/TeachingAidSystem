<template>
  <StudentShell title="智能组卷">
    <template #topbar-extra>
      <span class="top-tip">AI 按你的要求从题库中挑题组卷</span>
      <button class="icon-btn" title="隐藏 / 显示左侧栏" @click="sideOff = !sideOff"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></svg></button>
    </template>
  <div class="page-root">

    <div class="workspace" :class="{ 'side-off': sideOff }">
      <aside class="side">
        <div class="side-head"><span>我的试卷</span><button id="newBtn" @click="newPaper">+ 新建</button></div>
        <button id="newCompose" class="new-compose" @click="newPaper"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg>AI 组卷</button>
        <div class="side-label">已保存试卷</div>
        <div id="paperList" class="paper-list">
          <div v-for="p in myPapers" :key="p.id" class="pitem" :class="{ active: paperName === p.name }" @click="loadPaper(p)">
            <span class="t">{{ p.name }}</span><button class="del" @click.stop="removePaper(p.id)">×</button>
          </div>
          <div v-if="!myPapers.length" class="side-empty">暂无已保存试卷</div>
        </div>
        <div class="side-foot"><button @click="router.push('/student/question-bank')">→ 前往题库管理</button></div>
      </aside>

      <section class="center">
        <div class="tabs">
          <button class="tab" :class="{ active: view === 'ai' }" @click="view = 'ai'">AI 组卷</button>
          <button class="tab" :class="{ active: view === 'search' }" @click="view = 'search'">检索组卷</button>
        </div>

        <div id="view-ai" class="view" :class="{ active: view === 'ai' }">
          <div id="chat" class="chat">
            <div v-if="!chat.length" id="empty" class="empty">
              <div class="mark"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><path d="M14 2v6h6M9 13h6M9 17h4" /></svg></div>
              <h1>说清楚要求，剩下的交给我</h1>
              <p>例如：出一套栈与队列的单元测试，5 道单选、2 道填空、2 道判断，难度中等。</p>
              <div id="examples" class="cards">
                <div class="card" @click="requirement = '出一套栈与队列的单元测试，5道单选、2道填空、2道判断，难度中等'"><b>按知识点组卷</b><span>栈与队列 · 单选/填空/判断</span></div>
                <div class="card" @click="requirement = '出一套数据结构期中试卷，10道选择题、2道判断题，难度偏难'"><b>期中模拟卷</b><span>综合知识点 · 偏难</span></div>
                <div class="card" @click="requirement = '生成一套以查找和排序为主的练习卷，8道题，难度简单'"><b>专项练习</b><span>查找、排序 · 简单</span></div>
                <div class="card" @click="requirement = '随机出一套题，包含单选、多选、判断各2道，中等难度'"><b>混合题型</b><span>随机知识点 · 中等</span></div>
              </div>
            </div>
            <div v-else id="thread" class="thread">
              <div v-for="(m, i) in chat" :key="i" class="msg" :class="m.role">
                <div class="av">{{ m.role === 'user' ? '我' : 'AI' }}</div>
                <div class="stack">
                  <div class="bubble">{{ m.text }}<div v-if="m.result" class="result-card"><h4>{{ m.result.title }}</h4><div class="meta">{{ m.result.meta }}</div><div class="acts"><button class="btn btn-primary btn-sm" @click="view = 'search'">查看试卷</button><button class="btn btn-ghost btn-sm" @click="regen">重新组卷</button></div></div></div>
                  <div class="stamp">{{ m.role === 'user' ? '刚刚' : 'AI 助手' }}</div>
                </div>
              </div>
            </div>
          </div>
          <div class="composer-wrap">
            <div class="composer">
              <textarea id="input" v-model="requirement" rows="1" placeholder="描述你的组卷要求，例如：出一套栈与队列的单元测验，5道单选…" @keydown.enter.prevent="sendReq"></textarea>
              <button id="send" class="send" :class="{ active: !!requirement.trim() }" title="发送" @click="sendReq"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z" /></svg></button>
            </div>
            <div class="composer-foot"><span>Enter 发送 · Shift + Enter 换行</span><span>题库共 <b>{{ studentStore.questions.length }}</b> 道题可选</span></div>
          </div>
        </div>

        <div id="view-search" class="view" :class="{ active: view === 'search' }">
          <div class="search-view">
            <div class="search-filters">
              <div class="search-bar">
                <input id="sKw" v-model="kw" class="input search" placeholder="搜索题干 / 答案" />
                <select id="sType" v-model="typeFilter" class="input"><option value="">全部题型</option><option>单选题</option><option>多选题</option><option>填空题</option><option>判断题</option></select>
                <select id="sDiff" v-model="diffFilter" class="input"><option value="">全部难度</option><option>简单</option><option>中等</option><option>困难</option></select>
                <select id="sPoint" v-model="pointFilter" class="input"><option value="">全部知识点</option><option v-for="c in studentStore.kb.cats" :key="c.id">{{ c.name }}</option></select>
                <button id="clearSel" class="btn btn-ghost" @click="clearFilters">清空已选</button>
              </div>
            </div>
            <div class="search-results">
              <div class="results-head"><span>题目列表 · 点击「加入试卷」选题</span><span id="resultCount">筛选 {{ searchResults.length }} 道 · 已选 {{ current.length }} 道</span></div>
              <div id="searchList">
                <div v-for="q in searchResults" :key="q.id" class="qrow" :class="{ added: current.some((x) => x.id === q.id) }">
                  <div class="qb"><div class="qt">{{ q.stem }}</div><div v-if="q.options && q.options.length" class="qopts"><span v-for="(o, oi) in q.options" :key="oi" class="qopt">{{ String.fromCharCode(65 + oi) }}. {{ String(o).replace(/^[A-Da-d][.．、:：]\s*/, '') }}</span></div><div class="qm"><span class="tag" :class="q.type">{{ typeName(q.type) }}</span><span class="tag" :class="q.difficulty">{{ q.difficulty }}</span>{{ q.point }} · {{ q.score }} 分 · 答案 {{ q.answer }}</div></div>
                  <button class="btn btn-sm" :class="current.some((x) => x.id === q.id) ? 'btn-ghost' : 'btn-primary'" @click="addToPaper(q)">{{ current.some((x) => x.id === q.id) ? '已加入' : '加入试卷' }}</button>
                </div>
                <div v-if="!searchResults.length" class="empty-note">没有匹配的题目</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <aside class="preview">
        <div class="pv-head">
          <h3>当前试卷</h3>
          <div class="meta" id="pvMeta">{{ current.length ? `${current.length} 道题 · 共 ${totalScore} 分` : '尚未组卷' }}</div>
          <input id="paperTitle" v-model="paperName" class="title-input" placeholder="试卷名称" />
        </div>
        <div id="pvBody" class="pv-body">
          <div v-if="!current.length" class="pv-empty">AI 组卷或检索添加题目后<br>试卷内容显示在这里</div>
          <div v-for="(q, i) in current" :key="q.id" class="pv-item"><button class="rm" title="移除" @click="removeFromPaper(q.id)">×</button><div class="n">{{ i + 1 }}. {{ q.type }} · {{ q.score }} 分 · {{ q.point }}</div><div class="s">{{ q.stem }}</div><div class="a">答案：{{ q.answer }}</div></div>
        </div>
        <div class="pv-foot">
          <button class="btn btn-primary" @click="savePaper">保存试卷</button>
          <button class="btn btn-ghost" @click="printPaper">导出打印</button>
          <button class="btn btn-ghost" @click="current = []">清空</button>
        </div>
      </aside>
    </div>
    <div id="toast" class="toast" :class="{ show: !!tip }">{{ tip }}</div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
    </div>
  </StudentShell>

</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, type Question } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const router = useRouter()
const err = ref('')
const view = ref<'ai' | 'search'>('ai'); const sideOff = ref(false)
const chat = ref<{ role: string; text: string; result?: { title: string; meta: string } }[]>([])
const requirement = ref(''); const kw = ref(''); const typeFilter = ref(''); const diffFilter = ref(''); const pointFilter = ref(''); const tip = ref('')
const current = ref<Question[]>([]); const paperName = ref('我的组卷')
const totalScore = computed(() => current.value.reduce((s, q) => s + q.score, 0))
const myPapers = computed(() => studentStore.papers.filter((p: any) => Number(p.published ?? 1) === 0 || p.ownerId))
onMounted(() => { void connectBackend() })
const typeName = (t: string) => ({ single: '单选题', multi: '多选题', judge: '判断题', blank: '简答题' }[t] ?? t)
const searchResults = computed(() => studentStore.questions.filter((q) => (!typeFilter.value || q.type === typeFilter.value || typeName(q.type) === typeFilter.value) && (!diffFilter.value || q.difficulty === diffFilter.value) && (!pointFilter.value || q.point === pointFilter.value) && (!kw.value || q.stem.includes(kw.value) || q.point.includes(kw.value))))
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const clearFilters = () => { kw.value = ''; typeFilter.value = ''; diffFilter.value = ''; pointFilter.value = '' }

const sendReq = () => {
  if (!requirement.value.trim()) return
  chat.value.push({ role: 'user', text: requirement.value })
  const req = requirement.value
  requirement.value = ''
  window.setTimeout(() => generate(req), 300)
}
const generate = async (req: string) => {
  err.value = ''
  try {
    const res: any = await eduApi.generatePaper({ requirement: req })
    const qs: any[] = Array.isArray(res?.questions) ? res.questions : []
    if (qs.length) {
      current.value = qs.map((q: any) => ({ ...q, options: typeof q.options === 'string' ? JSON.parse(q.options || '[]') : (q.options || []) }))
      chat.value.push({ role: 'assistant', text: 'AI 已生成试卷：', result: { title: paperName.value || 'AI 组卷', meta: `${current.value.length} 道题 · 共 ${totalScore.value} 分` } })
    } else {
      current.value = []
      chat.value.push({ role: 'assistant', text: 'AI 组卷服务暂未返回题目，请到「检索组卷」手工选题。' })
    }
  } catch { chat.value.push({ role: 'assistant', text: 'AI 组卷服务暂不可用，请到「检索组卷」手工选题。' }) }
}
const regen = () => {
  const lastUser = [...chat.value].reverse().find((m) => m.role === 'user')
  if (!lastUser) return newPaper()
  void generate(lastUser.text)
}
const addToPaper = (q: Question) => { if (!current.value.some((x) => x.id === q.id)) current.value.push(q); toast('已加入试卷') }
const removeFromPaper = (id: string) => { current.value = current.value.filter((q) => q.id !== id) }
const newPaper = () => { current.value = []; chat.value = []; paperName.value = '我的组卷'; toast('已新建空白试卷') }
const savePaper = async () => {
  if (!current.value.length) return toast('请先选入题目')
  err.value = ''
  try {
    await eduApi.addPaper({ classId: studentStore.currentUser.id || 'c1', ownerId: studentStore.currentUser.id, name: paperName.value, subject: 'AI 组卷', date: String(Date.now()), ids: JSON.stringify(current.value.map((q) => q.id)), published: 0 })
    await connectBackend(); toast('试卷已保存')
  } catch (e: any) { err.value = e?.message || '保存试卷失败' }
}
const loadPaper = (p: { name: string; ids: string[] }) => { current.value = studentStore.questions.filter((q) => p.ids.includes(q.id)); paperName.value = p.name; toast('已载入试卷') }
const removePaper = async (id: string) => {
  err.value = ''
  try { await eduApi.deletePaper(id); await connectBackend(); toast('试卷已删除') }
  catch (e: any) { err.value = e?.message || '删除试卷失败' }
}
const printPaper = () => {
  const html = current.value.map((q, i) => `<div style="margin:12px 0"><b>${i + 1}. ${q.stem}</b>${q.options.map((o) => `<div>${o}</div>`).join('')}</div>`).join('')
  const w = window.open('', '_blank')
  if (w) { w.document.write(`<html><body style="font-family:Microsoft YaHei;padding:30px"><h2>${paperName.value}</h2>${html}<script>window.onload=()=>window.print()<\/script></body></html>`); w.document.close() }
}
</script>

<style scoped src="@/styles/student/paper-gen.css"></style>
