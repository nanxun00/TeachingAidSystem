<template>
  <TeacherShell title="题库试卷">
    <div class="page-head">
      <div><div class="page-title">题库与试卷管理</div><div class="page-sub">共 {{ questions.length }} 道题目 · {{ papers.length }} 套试卷</div></div>
      <div class="row"><select v-model="clsId" class="select" style="width:180px"><option v-for="c in teacherStore.classes" :key="c.id" :value="c.id">{{ c.name }}</option></select><button class="btn btn-primary" @click="questionModal=true">+ 添加题目</button><button class="btn" @click="paperModal=true">上传试卷</button><button class="btn" @click="publish">发布到学生端</button></div>
    </div>

    <div class="tabs"><span class="tab" :class="{active:tab===0}" @click="tab=0">题目库</span><span class="tab" :class="{active:tab===1}" @click="tab=1">试卷库 ({{ papers.length }})</span></div>

    <div v-if="tab===0" class="card">
      <div class="card-head"><div class="row"><select v-model="typeFilter" class="select" style="width:140px"><option value="全部">全部题型</option><option>单选题</option><option>简答题</option><option>判断题</option></select><input v-model="kw" class="input" style="width:220px" placeholder="搜索题干" /></div><span class="small muted">{{ filteredQuestions.length }} 道题</span></div>
      <div class="table-wrap"><table><thead><tr><th>题干</th><th>题型</th><th>知识点</th><th>难度</th><th>分值</th><th>所属试卷</th><th>操作</th></tr></thead><tbody>
        <tr v-for="q in filteredQuestions" :key="q.id"><td class="stem">{{ q.stem }}</td><td><span class="tag tag-purple">{{ q.type }}</span></td><td>{{ q.point }}</td><td><span class="tag" :class="q.difficulty==='简单'?'tag-green':q.difficulty==='中等'?'tag-orange':'tag-red'">{{ q.difficulty }}</span></td><td>{{ q.score }}</td><td>{{ q.paper }}</td><td><a @click="viewQ=q">查看</a><a class="danger" @click="removeQ(q.id)">删除</a></td></tr>
      </tbody></table></div>
      <div v-if="!filteredQuestions.length" class="empty">暂无题目</div>
    </div>

    <div v-else class="grid g3">
      <div v-for="p in papers" :key="p.id" class="card paper" @click="viewPaper=p">
        <div class="row" style="justify-content:space-between"><b>{{ p.name }}</b><span class="tag tag-blue">{{ p.ids.length }} 题</span></div>
        <div class="small muted">{{ p.subject }} · {{ fmtDate(p.date) }}</div>
        <div class="qprev"><span v-for="q in paperQuestions(p)" :key="q.id">{{ q.stem.slice(0,14) }}…</span></div>
        <div class="row" style="justify-content:flex-end"><a @click.stop="renamePaper(p)">重命名</a><a class="danger" @click.stop="removePaper(p.id)">删除</a></div>
      </div>
      <div v-if="!papers.length" class="empty">暂无试卷</div>
    </div>

    <div v-if="questionModal" class="modal-mask" @click.self="questionModal=false"><div class="modal"><div class="modal-head"><span>添加题目</span><span class="x" @click="questionModal=false">×</span></div><div class="modal-body">
      <div class="field"><label>题干</label><input v-model="qForm.stem" class="input" /></div>
      <div class="form-grid" style="margin-top:12px"><div class="field"><label>题型</label><select v-model="qForm.type" class="select"><option>单选题</option><option>简答题</option><option>判断题</option></select></div><div class="field"><label>难度</label><select v-model="qForm.difficulty" class="select"><option>简单</option><option>中等</option><option>困难</option></select></div><div class="field"><label>知识点</label><select v-model="qForm.point" class="select"><option v-for="c in teacherStore.cats" :key="c.id">{{ c.name }}</option></select></div><div class="field"><label>分值</label><input v-model.number="qForm.score" type="number" class="input" /></div></div>
      <div class="field" style="margin-top:12px"><label>选项（每行一个）</label><textarea v-model="qForm.optionsText" class="textarea" placeholder="A. 选项一&#10;B. 选项二"></textarea></div>
      <div class="form-grid" style="margin-top:12px"><div class="field"><label>答案</label><input v-model="qForm.answer" class="input" /></div><div class="field"><label>解析</label><input v-model="qForm.analysis" class="input" /></div></div>
    </div><div class="modal-foot"><button class="btn" @click="questionModal=false">取消</button><button class="btn btn-primary" @click="saveQuestion">保存</button></div></div></div>

    <div v-if="paperModal" class="modal-mask" @click.self="paperModal=false"><div class="modal"><div class="modal-head"><span>上传试卷</span><span class="x" @click="paperModal=false">×</span></div><div class="modal-body"><div class="field"><label>试卷名称</label><input v-model="paperForm.name" class="input" /></div><div class="field" style="margin-top:12px"><label>批量录入题目（每行：题型|知识点|题干|答案）</label><textarea v-model="paperText" class="textarea" style="min-height:150px" placeholder="单选题|数据结构基本概念|数据结构研究什么？|A"></textarea></div></div><div class="modal-foot"><button class="btn" @click="paperModal=false">取消</button><button class="btn btn-primary" @click="savePaper">解析并保存</button></div></div></div>

    <div v-if="viewQ" class="modal-mask" @click.self="viewQ=null"><div class="modal"><div class="modal-head"><span>题目详情</span><span class="x" @click="viewQ=null">×</span></div><div class="modal-body"><h3>{{ viewQ.stem }}</h3><div v-for="(o,i) in viewQ.options" :key="i" class="small" style="padding:4px 0">{{ o }}</div><div style="margin-top:14px"><b>答案：</b>{{ viewQ.answer }}</div><div class="small muted">解析：{{ viewQ.analysis }}</div></div><div class="modal-foot"><button class="btn" @click="viewQ=null">关闭</button></div></div></div>
    <div v-if="viewPaper" class="modal-mask" @click.self="viewPaper=null"><div class="modal"><div class="modal-head"><span>{{ viewPaper.name }}</span><span class="x" @click="viewPaper=null">×</span></div><div class="modal-body"><div v-for="q in paperQuestions(viewPaper)" :key="q.id" class="small" style="padding:6px 0;border-bottom:1px solid var(--line)">{{ q.stem }}</div></div><div class="modal-foot"><button class="btn" @click="viewPaper=null">关闭</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore, uid, fmtDate, type Question } from '@/stores/demoData'

const clsId = ref('c1'); const tab = ref(0); const kw = ref(''); const typeFilter = ref('全部')
const questions = computed(() => teacherStore.questions)
const papers = computed(() => teacherStore.papers.filter((p) => p.classId === clsId.value))
const filteredQuestions = computed(() => questions.value.filter((q) => (typeFilter.value === '全部' || q.type === typeFilter.value) && (!kw.value || q.stem.includes(kw.value))))
const paperQuestions = (p: { ids: string[] }) => teacherStore.questions.filter((q) => p.ids.includes(q.id))
const removeQ = (id: string) => { teacherStore.questions = teacherStore.questions.filter((q) => q.id !== id); toast('已删除题目') }
const removePaper = (id: string) => { teacherStore.papers = teacherStore.papers.filter((p) => p.id !== id); toast('已删除试卷') }
const renamePaper = (p: { name: string }) => { const n = window.prompt('新试卷名称', p.name); if (n) p.name = n }
const publish = () => toast('已发布试卷与题目到学生端')

const questionModal = ref(false); const paperModal = ref(false); const tip = ref('')
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const qForm = reactive({ stem: '', type: '单选题', difficulty: '简单', point: '', score: 5, optionsText: '', answer: '', analysis: '', paper: '数据结构期中考试卷' })
const saveQuestion = () => { if (!qForm.stem) return toast('请输入题干'); teacherStore.questions.push({ id: uid(), paper: qForm.paper, type: qForm.type, point: qForm.point || '未分类', difficulty: qForm.difficulty, score: qForm.score, stem: qForm.stem, options: qForm.optionsText.split('\n').filter(Boolean), answer: qForm.answer, analysis: qForm.analysis }); questionModal.value = false; Object.assign(qForm, { stem: '', optionsText: '', answer: '', analysis: '' }); toast('题目已保存') }
const paperForm = reactive({ name: '' }); const paperText = ref('')
const savePaper = () => {
  if (!paperForm.name) return toast('请输入试卷名称')
  const lines = paperText.value.split('\n').map((l) => l.trim()).filter(Boolean)
  const ids: string[] = []
  lines.forEach((l) => { const [type, point, stem, answer] = l.split('|'); const q: Question = { id: uid(), paper: paperForm.name, type: type ?? '单选题', point: point ?? '未分类', difficulty: '中等', score: 5, stem: stem ?? '', options: [], answer: answer ?? '', analysis: '' }; teacherStore.questions.push(q); ids.push(q.id) })
  teacherStore.papers.push({ id: uid(), classId: clsId.value, name: paperForm.name, subject: '综合', date: Date.now(), ids })
  paperModal.value = false; paperForm.name = ''; paperText.value = ''; toast(`试卷已保存，解析 ${ids.length} 道题`)
}
const viewQ = ref<Question | null>(null)
const viewPaper = ref<{ id: string; name: string; subject: string; date: number; ids: string[] } | null>(null)
</script>

<style scoped>
.stem { max-width: 280px; white-space: normal; }
.paper { padding: 16px; cursor: pointer; }
.paper:hover { border-color: #93c5fd; }
.qprev { display: flex; flex-direction: column; gap: 4px; margin: 12px 0; color: var(--ink-3); }
td a { margin-right: 12px; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
</style>
