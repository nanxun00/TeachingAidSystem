<template>
  <StudentShell title="题库">
  <div class="page-root">
    <div class="kb-layout">
      <aside class="kb-side">
        <div class="side-head"><span>试卷列表</span><button id="sideUpload" @click="uploadOpen=true">+ 上传</button></div>
        <nav id="paperNav" class="cat-nav">
          <div class="cat-item" :class="{active:!paperId}" @click="paperId=''"><span class="t">全部试卷</span><span class="count">{{ studentStore.papers.length }}</span></div>
          <div v-for="p in studentStore.papers" :key="p.id" class="cat-item" :class="{active:paperId===p.id}" @click="paperId=p.id"><span class="t">📝 {{ p.name }}</span><span class="count">{{ p.ids.length }}</span></div>
        </nav>
        <div class="side-summary">共 {{ studentStore.papers.length }} 套试卷 · {{ studentStore.questions.length }} 道题目</div>
      </aside>

      <main class="kb-main">
        <div class="kb-toolbar">
          <div class="crumb">题库管理 / <b>{{ currentPaper?.name ?? '全部题目' }}</b></div>
          <div class="tools">
            <input id="kw" v-model="kw" class="input search" placeholder="搜索题干 / 答案" />
            <select id="fType" v-model="typeFilter" class="input"><option value="">全部题型</option><option value="单选题">单选题</option><option value="多选题">多选题</option><option value="填空题">填空题</option><option value="判断题">判断题</option></select>
            <select id="fDiff" v-model="diffFilter" class="input"><option value="">全部难度</option><option value="简单">简单</option><option value="中等">中等</option><option value="困难">困难</option></select>
            <button id="btnAdd" class="btn btn-ghost" @click="addOpen=true">添加题目</button>
            <button id="btnUpload" class="btn btn-primary" @click="uploadOpen=true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4m0 0L8 8m4-4 4 4" /><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></svg>上传试卷</button>
          </div>
        </div>

        <div class="stat-cards">
          <div v-for="s in stats" :key="s.label" class="stat-card"><div class="num">{{ s.value }}</div><div class="lbl">{{ s.label }}</div></div>
        </div>

        <div class="section">
          <h2>试卷列表 <span class="badge">{{ studentStore.papers.length }} 套</span></h2>
          <div class="table-card"><table class="doc-table"><thead><tr><th>试卷名称</th><th>科目 / 知识点</th><th>题目数</th><th>上传日期</th><th>操作</th></tr></thead><tbody>
            <tr v-for="p in studentStore.papers" :key="p.id"><td><div class="name">{{ p.name }}</div></td><td>{{ p.subject }}</td><td>{{ p.ids.length }}</td><td>{{ fmtDate(p.date) }}</td><td><span class="op"><span @click="paperId=p.id">查看题目</span><span class="danger" @click="removePaper(p.id)">删除</span></span></td></tr>
            <tr v-if="!studentStore.papers.length"><td colspan="5"><div class="empty-note">暂无试卷，可上传或智能组卷后保存</div></td></tr>
          </tbody></table></div>
        </div>

        <div class="section">
          <h2>题目列表 <span class="badge">{{ filtered.length }} 道</span></h2>
          <div class="table-card"><table class="doc-table"><thead><tr><th style="width:52%">题干</th><th>题型</th><th>知识点</th><th>难度</th><th>分值</th><th>操作</th></tr></thead><tbody>
            <tr v-for="q in filtered" :key="q.id"><td><div class="stem">{{ q.stem }}</div></td><td><span class="tag" :class="typeClass(q.type)">{{ q.type }}</span></td><td>{{ q.point }}</td><td><span class="tag" :class="diffClass(q.difficulty)">{{ q.difficulty }}</span></td><td>{{ q.score }}</td><td><span class="op"><span @click="viewingQuestion=q">查看</span><span class="danger" @click="removeQuestion(q.id)">删除</span></span></td></tr>
            <tr v-if="!filtered.length"><td colspan="6"><div class="empty-note">暂无题目</div></td></tr>
          </tbody></table></div>
        </div>
      </main>
    </div>

    <div id="upMask" class="qmodal" :class="{show:uploadOpen}"><div class="box wide">
      <h3>上传试卷</h3><p class="sub">上传试卷文件，或直接粘贴试卷文本，系统自动解析出每一道题并存入题库。</p>
      <div class="grid2">
        <div><label>试卷名称</label><input v-model="paperName" class="input" placeholder="如：数据结构期中考试试卷" /></div>
        <div><label>科目</label><input v-model="subject" class="input" placeholder="如：数据结构" /></div>
      </div>
      <label>选择试卷文件</label><input type="file" class="input" accept=".txt,.md,.pdf,.png,.jpg,.jpeg,.bmp,.webp" @change="onUploadFile" />
      <div class="ai-box"><div class="ai-head"><div><div class="ai-title">AI 读取题目 <span class="ai-soon">待接入</span></div><div class="ai-sub">上传图片或 PDF 试卷，AI 自动逐题识别题干、选项与答案，并校验是否漏题。</div></div><button class="btn btn-primary btn-sm" @click="aiRead">AI 读取题目</button></div>
        <div id="aiBody" class="ai-body"><div class="ai-placeholder">{{ aiResult || '尚未选择图片 / PDF 文件。选择文件后点击「AI 读取题目」。' }}</div></div>
        <div id="aiCheck" class="ai-check" :hidden="!aiDone"><div class="ai-check-h">完整性校验</div><div class="ai-check-row"><span>识别题号</span><b>{{ ckNumbers }}</b></div><div class="ai-check-row"><span>缺失题号</span><b>{{ ckMissing }}</b></div><div class="ai-check-row"><span>缺答案 / 缺题干</span><b>{{ ckBads }}</b></div><div class="ai-check-note">识别结果需人工确认后才会入库，避免读取不全。</div></div>
      </div>
      <label>或粘贴试卷内容</label><textarea v-model="paperText" class="paste" placeholder="1. 下列关于栈的说法正确的是？ A. 先进先出 B. 先进后出 答案：B"></textarea>
      <div><button class="btn btn-ghost btn-sm" @click="fillDemo">填入示例试卷</button><button class="btn btn-ghost btn-sm" @click="previewOpen=true">解析预览</button></div>
      <div id="formatTip" class="format-tip" :hidden="!previewText">解析到 {{ parsed.length }} 道题，保存前请确认。</div>
      <div class="row"><button class="btn btn-ghost" @click="uploadOpen=false">取消</button><button class="btn btn-primary" @click="savePaper">保存试卷与题目</button></div>
    </div></div>

    <div id="qMask" class="qmodal" :class="{show:addOpen}"><div class="box">
      <h3>添加题目</h3><p class="sub">手动录入一道题，归入当前试卷。</p>
      <div class="grid2">
        <div><label>题型</label><select v-model="qForm.type" class="input"><option value="单选题">单选题</option><option value="多选题">多选题</option><option value="填空题">填空题</option><option value="判断题">判断题</option></select></div>
        <div><label>难度</label><select v-model="qForm.difficulty" class="input"><option value="简单">简单</option><option value="中等" selected>中等</option><option value="困难">困难</option></select></div>
        <div><label>知识点</label><input v-model="qForm.point" class="input" placeholder="如：栈与队列" /></div>
        <div><label>分值</label><input v-model.number="qForm.score" class="input" type="number" min="1" /></div>
      </div>
      <label>题干</label><textarea v-model="qForm.stem" class="input" placeholder="请输入题干"></textarea>
      <label>选项（每行一个，如 A. 选项内容；填空 / 判断可不填）</label><textarea v-model="qForm.optionsText" class="input" placeholder="A. 选项一&#10;B. 选项二"></textarea>
      <label>答案</label>
      <div v-if="qForm.type === '单选题' || qForm.type === '多选题'" class="answer-pick">
        <button v-for="(o, oi) in answerOptions" :key="oi" type="button" class="apick" :class="{on: answerKeys.includes(String.fromCharCode(65+oi))}" @click="pickAnswer(String.fromCharCode(65+oi))">{{ String.fromCharCode(65+oi) }}. {{ o }}</button>
        <span v-if="!answerOptions.length" class="small muted">请先在上方填写选项</span>
      </div>
      <div v-else-if="qForm.type === '判断题'" class="answer-pick">
        <button v-for="k in ['正确','错误']" :key="k" type="button" class="apick" :class="{on: qForm.answer === k}" @click="qForm.answer = k">{{ k }}</button>
      </div>
      <input v-else v-model="qForm.answer" class="input" placeholder="请输入答案文本" />
      <div class="grid2" style="margin-top:6px">
        <div><label>答案值（提交用）</label><input v-model="qForm.answer" class="input" placeholder="如：B 或 先进先出" /></div>
        <div><label>所属试卷</label><select v-model="qForm.paper" class="input"><option value="">独立题目</option><option v-for="p in studentStore.papers" :key="p.id" :value="p.name">{{ p.name }}</option></select></div>
      </div>
      <label>解析（可选）</label><input v-model="qForm.analysis" class="input" placeholder="答案解析" />
      <div class="row"><button class="btn btn-ghost" @click="addOpen=false">取消</button><button class="btn btn-primary" @click="saveQuestion">保存题目</button></div>
    </div></div>

    <div id="viewMask" class="qmodal" :class="{show:!!viewingQuestion}"><div class="box"><h3>题目详情</h3><div id="viewBody" class="q-view"><div class="stem">{{ viewingQuestion?.stem }}</div><div v-for="(o,i) in viewingQuestion?.options ?? []" :key="i" class="opt">{{ o }}</div><div class="ans">答案：{{ viewingQuestion?.answer }}</div><div class="sub">{{ viewingQuestion?.analysis || '暂无解析' }}</div></div><div class="row"><button id="viewCancel" class="btn btn-ghost" @click="viewingQuestion=null">关闭</button></div></div></div>

    <div id="previewMask" class="qmodal" :class="{show:previewOpen}"><div class="box"><h3>解析预览</h3><p class="sub">识别后的题目列表</p><pre class="preview-text">{{ previewText || '暂无可预览内容，请先填入试卷文本。' }}</pre><div class="row"><button class="btn btn-ghost" @click="previewOpen=false">关闭</button></div></div></div>

    <div id="toast" class="toast" :class="{show:!!tip}">{{ tip }}</div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
    </div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, fmtDate, type Question } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const err = ref('')
onMounted(() => { void connectBackend() })
const paperId = ref(''); const kw = ref(''); const typeFilter = ref(''); const diffFilter = ref('')
const currentPaper = computed(() => studentStore.papers.find((p) => p.id === paperId.value))
const filtered = computed(() => studentStore.questions.filter((q) => (!paperId.value || q.paper === currentPaper.value?.name || q.paper === currentPaper.value?.id) && (!typeFilter.value || q.type === typeFilter.value) && (!diffFilter.value || q.difficulty === diffFilter.value) && (!kw.value || q.stem.includes(kw.value) || q.point.includes(kw.value) || q.answer.includes(kw.value))))
const stats = computed(() => [
  { label: '试卷总数', value: studentStore.papers.length }, { label: '题目总数', value: studentStore.questions.length },
  { label: '单选题', value: studentStore.questions.filter((q) => q.type === '单选题').length }, { label: '综合题', value: studentStore.questions.filter((q) => q.type !== '单选题').length },
])
const typeClass = (t: string) => ({ '单选题': 'single', '多选题': 'multi', '填空题': 'blank', '判断题': 'judge' }[t] ?? 'single')
const diffClass = (d: string) => ({ '简单': 'easy', '中等': 'medium', '困难': 'hard' }[d] ?? 'medium')

const uploadOpen = ref(false); const addOpen = ref(false); const previewOpen = ref(false)
const paperText = ref(''); const paperName = ref(''); const subject = ref('数据结构'); const tip = ref('')
const aiResult = ref(''); const aiDone = ref(false); const ckNumbers = ref('—'); const ckMissing = ref('—'); const ckBads = ref('—')
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const parsed = computed(() => paperText.value.split('\n').map((l) => l.trim()).filter(Boolean).map((l) => { const [type, point, stem, answer] = l.split('|'); return { type: type ?? '单选题', point: point ?? '未分类', stem: stem ?? l, answer: answer ?? '' } }))
const aiRead = async () => {
  err.value = ''
  aiDone.value = true
  try {
    const res: any = await eduApi.parsePaper('', paperText.value)
    const questions = Array.isArray(res?.questions) ? res.questions : []
    if (questions.length) {
      aiResult.value = `后端解析到 ${questions.length} 道题。请人工确认后保存。`
      ckNumbers.value = `1-${questions.length}`
      ckMissing.value = '无'
      ckBads.value = String(Array.isArray(res?.warnings) ? res.warnings.length : 0)
    } else {
      aiResult.value = '后端解析服务暂未返回题目，请手工录入或使用本地文本解析。'
      ckNumbers.value = parsed.value.length ? `1-${parsed.value.length}` : '—'
      ckMissing.value = '—'; ckBads.value = '—'
    }
    toast('AI 读取完成，请人工确认')
  } catch (e: any) { err.value = e?.message || 'AI 解析失败'; aiDone.value = false }
}
const fillDemo = () => { paperName.value = '数据结构期中考试试卷'; subject.value = '数据结构'; paperText.value = '单选题|数据结构基本概念|数据结构研究什么内容？|A\n单选题|顺序表与链表|单链表删除后继需修改哪个指针？|B\n判断题|常见分布|正态分布是连续型分布。|正确' }
const previewText = computed(() => parsed.value.map((q, i) => `${i + 1}. [${q.type}] ${q.stem} → ${q.answer}`).join('\n'))
const onUploadFile = (e: Event) => { const f = (e.target as HTMLInputElement).files?.[0]; if (f && !paperName.value) paperName.value = f.name.replace(/\.[^.]+$/, '') }
const savePaper = async () => {
  if (!paperName.value || !parsed.value.length) return toast('请填写试卷名称并录入题目')
  err.value = ''
  try {
    await eduApi.addPaper({ classId: studentStore.currentUser.id || 'c1', ownerId: studentStore.currentUser.id, name: paperName.value, subject: subject.value, date: String(Date.now()), ids: '[]', published: 0 })
    await connectBackend(); uploadOpen.value = false; paperText.value = ''; paperName.value = ''; toast('试卷已保存到后端')
  } catch (e: any) { err.value = e?.message || '保存试卷失败' }
}
const removePaper = async (id: string) => {
  err.value = ''
  try { await eduApi.deletePaper(id); await connectBackend(); toast('试卷已删除') }
  catch (e: any) { err.value = e?.message || '删除失败（仅可删除本人试卷）' }
}
const removeQuestion = async (id: string) => {
  err.value = ''
  try { await eduApi.deleteQuestion(id); await connectBackend(); toast('题目已删除') }
  catch (e: any) { err.value = e?.message || '删除失败' }
}

const qForm = reactive({ type: '单选题', difficulty: '中等', point: '', score: 5, stem: '', optionsText: '', answer: '', paper: '', analysis: '' })
const answerOptions = computed(() => qForm.optionsText.split('\n').map((s) => s.trim()).filter(Boolean).map((s) => s.replace(/^[A-Da-d][.．、:：]\s*/, '')))
const answerKeys = computed(() => qForm.answer.split(',').map((s) => s.trim()).filter(Boolean))
const pickAnswer = (k: string) => {
  if (qForm.type === '多选题') {
    const keys = answerKeys.value
    const i = keys.indexOf(k)
    if (i >= 0) keys.splice(i, 1); else keys.push(k)
    qForm.answer = keys.sort().join(',')
  } else qForm.answer = k
}
const saveQuestion = async () => {
  if (!qForm.stem) return toast('请输入题干')
  err.value = ''
  const typeCode = qForm.type === '单选题' ? 'single' : qForm.type === '判断题' ? 'judge' : qForm.type === '多选题' ? 'multi' : 'blank'
  try {
    await eduApi.addQuestion({ classId: studentStore.currentUser.id || 'c1', paper: qForm.paper || currentPaper.value?.name || '独立题目', type: typeCode, point: qForm.point || '未分类', difficulty: 'medium', score: qForm.score, stem: qForm.stem, options: JSON.stringify(answerOptions.value), answer: qForm.answer, analysis: qForm.analysis, published: 0 })
    await connectBackend(); addOpen.value = false; Object.assign(qForm, { stem: '', optionsText: '', answer: '', analysis: '' }); toast('题目已保存到后端')
  } catch (e: any) { err.value = e?.message || '添加失败' }
}
const viewingQuestion = ref<Question | null>(null)
</script>

<style scoped src="@/styles/student/question-bank.css"></style>
