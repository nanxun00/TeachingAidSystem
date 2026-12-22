<template>
  <StudentShell title="智能组卷">
    <template #topbar-extra>
      <span class="top-tip">AI 按你的要求从题库中挑题组卷</span>
      <button class="icon-btn" title="隐藏 / 显示左侧栏" @click="sideOff = !sideOff"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></svg></button>
    </template>
  <div class="page-root">

    <div class="workspace" :class="{ 'side-off': sideOff }">
      <aside class="side">
        <button id="newCompose" class="new-compose" @click="newChat"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg>新对话</button>
        <div class="side-head"><span>对话历史</span><span class="side-count">{{ conversations.length }}</span></div>
        <div id="convList" class="conv-list">
          <div v-for="c in conversations" :key="c.id" class="pitem" :class="{ active: activeId === c.id }" @click="selectConv(c)">
            <svg class="conv-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" /></svg>
            <span class="t">{{ convTitle(c) }}</span><button class="del" title="删除对话" @click.stop="removeConv(c.id)">×</button>
          </div>
        </div>
        <div class="side-head side-head-sub"><span>已保存试卷</span><button id="newBtn" @click="newPaper">+ 新建</button></div>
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
              <div class="mark"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" /><path d="M18 16l.7 1.8L20.5 18.5l-1.8.7L18 21l-.7-1.8-1.8-.7 1.8-.7z" /></svg></div>
              <h1>今天想组一套什么卷？</h1>
              <p>描述知识点、题型和难度，我从题库里帮你挑题</p>
              <div id="examples" class="chips">
                <button class="chip" @click="requirement = '出一套栈与队列的单元测试，5道单选、2道填空、2道判断，难度中等'">数据结构 · 期中模拟</button>
                <button class="chip" @click="requirement = '出一套数据结构期中试卷，10道选择题、2道判断题，难度偏难'">栈与队列 · 单元测</button>
                <button class="chip" @click="requirement = '生成一套以查找和排序为主的练习卷，8道题，难度简单'">查找排序 · 专项练</button>
                <button class="chip" @click="requirement = '随机出一套题，包含单选、多选、判断各2道，中等难度'">随机混合题型</button>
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
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, type Question } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'

type ChatMsg = { role: string; text: string; result?: { title: string; meta: string } }
type Conversation = { id: string; title: string; msgs: ChatMsg[]; current: Question[]; paperName: string; updatedAt: number }
const router = useRouter()
const err = ref('')
const view = ref<'ai' | 'search'>('ai'); const sideOff = ref(false)
const chat = ref<ChatMsg[]>([])
const requirement = ref(''); const kw = ref(''); const typeFilter = ref(''); const diffFilter = ref(''); const pointFilter = ref(''); const tip = ref('')
const current = ref<Question[]>([]); const paperName = ref('我的组卷')
const conversations = ref<Conversation[]>([]); const activeId = ref('')
const CHAT_KEY = 'student-paper-conversations-v1'
const totalScore = computed(() => current.value.reduce((s, q) => s + q.score, 0))
const myPapers = computed(() => studentStore.papers.filter((p: any) => Number(p.published ?? 1) === 0 || p.ownerId))

const convTitle = (c: Conversation) => c.title || '新对话'
const snapshot = () => {
  const c = conversations.value.find((x) => x.id === activeId.value)
  if (!c) return
  c.msgs = chat.value.slice(); c.current = current.value.slice(); c.paperName = paperName.value; c.updatedAt = Date.now()
}
const persist = () => { try { localStorage.setItem(CHAT_KEY, JSON.stringify(conversations.value)) } catch { /* 本地存储不可用时仅保留内存态 */ } }
const selectConv = (c: Conversation) => {
  snapshot(); activeId.value = c.id
  chat.value = (c.msgs || []).slice(); current.value = (c.current || []).slice(); paperName.value = c.paperName || '我的组卷'
}
const newChat = (silent = false) => {
  snapshot()
  const c: Conversation = { id: `c-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`, title: '新对话', msgs: [], current: [], paperName: '我的组卷', updatedAt: Date.now() }
  conversations.value.unshift(c); activeId.value = c.id
  chat.value = []; current.value = []; paperName.value = '我的组卷'
  persist(); if (!silent) toast('已新建对话')
}
const removeConv = (id: string) => {
  conversations.value = conversations.value.filter((x) => x.id !== id)
  if (activeId.value === id) {
    const next = conversations.value[0]
    if (next) selectConv(next)
    else { activeId.value = ''; chat.value = []; current.value = []; paperName.value = '我的组卷' }
  }
  persist()
}
watch([chat, current, paperName], () => { snapshot(); persist() }, { deep: true })
onMounted(() => {
  void connectBackend()
  try {
    const raw = localStorage.getItem(CHAT_KEY)
    const saved: Conversation[] = raw ? JSON.parse(raw) : []
    if (Array.isArray(saved) && saved.length) {
      conversations.value = saved
      selectConv(saved[0])
      return
    }
  } catch { /* 忽略损坏的本地历史 */ }
  newChat(true)
})
const typeName = (t: string) => ({ single: '单选题', multi: '多选题', judge: '判断题', blank: '简答题' }[t] ?? t)
const searchResults = computed(() => studentStore.questions.filter((q) => (!typeFilter.value || q.type === typeFilter.value || typeName(q.type) === typeFilter.value) && (!diffFilter.value || q.difficulty === diffFilter.value) && (!pointFilter.value || q.point === pointFilter.value) && (!kw.value || q.stem.includes(kw.value) || q.point.includes(kw.value))))
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const clearFilters = () => { kw.value = ''; typeFilter.value = ''; diffFilter.value = ''; pointFilter.value = '' }

const sendReq = () => {
  if (!requirement.value.trim()) return
  const req = requirement.value
  const active = conversations.value.find((x) => x.id === activeId.value)
  if (active && active.title === '新对话') active.title = req.length > 18 ? `${req.slice(0, 18)}…` : req
  chat.value.push({ role: 'user', text: req })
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
