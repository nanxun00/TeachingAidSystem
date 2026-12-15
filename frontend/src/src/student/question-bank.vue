<template>
  <StudentShell title="题库">
    <div class="page-head"><div><div class="page-title">我的题库</div><div class="page-sub">试卷与题目统一维护，支持解析预览</div></div><button class="btn btn-primary" @click="uploadOpen=true">+ 上传试卷</button></div>
    <div class="grid g4" style="margin-bottom:16px">
      <div v-for="s in stats" :key="s.label" class="card stat"><div class="label">{{ s.label }}</div><div class="num">{{ s.value }}</div></div>
    </div>
    <div class="grid g2">
      <div class="card">
        <div class="card-head"><span class="card-title">试卷列表 ({{ studentStore.papers.length }})</span></div>
        <div class="table-wrap"><table><thead><tr><th>试卷名称</th><th>学科</th><th>题量</th><th>日期</th></tr></thead><tbody>
          <tr v-for="p in studentStore.papers" :key="p.id"><td>{{ p.name }}</td><td>{{ p.subject }}</td><td>{{ p.ids.length }}</td><td>{{ fmtDate(p.date) }}</td></tr>
        </tbody></table></div>
        <div v-if="!studentStore.papers.length" class="empty">暂无试卷</div>
      </div>
      <div class="card">
        <div class="card-head"><span class="card-title">题目列表 ({{ filtered.length }})</span><select v-model="typeFilter" class="select" style="width:130px"><option value="全部">全部题型</option><option>单选题</option><option>简答题</option><option>判断题</option></select></div>
        <div class="table-wrap"><table><thead><tr><th>题干</th><th>题型</th><th>知识点</th><th>分值</th></tr></thead><tbody>
          <tr v-for="q in filtered.slice(0,10)" :key="q.id"><td class="stem">{{ q.stem }}</td><td><span class="tag tag-purple">{{ q.type }}</span></td><td>{{ q.point }}</td><td>{{ q.score }}</td></tr>
        </tbody></table></div>
        <div v-if="!filtered.length" class="empty">暂无题目</div>
      </div>
    </div>

    <div v-if="uploadOpen" class="modal-mask" @click.self="uploadOpen=false"><div class="modal" style="width:min(680px,100%)"><div class="modal-head"><span>上传试卷</span><span class="x" @click="uploadOpen=false">×</span></div><div class="modal-body">
      <div class="field"><label>试卷文本（每行：题型|知识点|题干|答案）</label><textarea v-model="paperText" class="textarea" style="min-height:140px" placeholder="单选题|数据结构基本概念|数据结构研究什么？|A"></textarea></div>
      <div class="row" style="margin-top:12px"><button class="btn" @click="aiRead">AI 读取题目</button><button class="btn" @click="fillDemo">填入示例试卷</button><button class="btn" @click="previewOpen=true">解析预览</button></div>
      <div class="field" style="margin-top:12px"><label>试卷名称</label><input v-model="paperName" class="input" /></div>
      <div v-if="parsed.length" class="parsed"><div v-for="(q,i) in parsed" :key="i" class="small" style="padding:4px 0">{{ i+1 }}. [{{ q.type }}] {{ q.stem }} → {{ q.answer }}</div></div>
    </div><div class="modal-foot"><button class="btn" @click="uploadOpen=false">取消</button><button class="btn btn-primary" @click="savePaper">保存试卷与题目</button></div></div></div>
    <div v-if="previewOpen" class="modal-mask" @click.self="previewOpen=false"><div class="modal"><div class="modal-head"><span>解析预览</span><span class="x" @click="previewOpen=false">×</span></div><div class="modal-body"><p class="small">{{ previewText || '暂无可预览内容，请先填入试卷文本。' }}</p></div><div class="modal-foot"><button class="btn" @click="previewOpen=false">关闭</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, fmtDate, type Question } from '@/stores/demoData'

const typeFilter = ref('全部')
const filtered = computed(() => studentStore.questions.filter((q) => typeFilter.value === '全部' || q.type === typeFilter.value))
const stats = computed(() => [
  { label: '试卷总数', value: studentStore.papers.length }, { label: '题目总数', value: studentStore.questions.length },
  { label: '单选题', value: studentStore.questions.filter((q) => q.type === '单选题').length }, { label: '简答题 / 判断', value: studentStore.questions.filter((q) => q.type !== '单选题').length },
])
const uploadOpen = ref(false); const previewOpen = ref(false); const paperText = ref(''); const paperName = ref(''); const tip = ref('')
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const parsed = computed(() => paperText.value.split('\n').map((l) => l.trim()).filter(Boolean).map((l) => { const [type, point, stem, answer] = l.split('|'); return { type: type ?? '单选题', point: point ?? '未分类', stem: stem ?? l, answer: answer ?? '' } }))
const aiRead = () => toast(`AI 识别到 ${parsed.value.length} 道题目`)
const fillDemo = () => { paperName.value = '数据结构自测卷'; paperText.value = '单选题|数据结构基本概念|数据结构研究什么内容？|A\n单选题|顺序表与链表|单链表删除后继需修改哪个指针？|B\n判断题|常见分布|正态分布是连续型分布。|正确' }
const previewText = ref('')
const savePaper = () => {
  if (!paperName.value || !parsed.value.length) return toast('请填写试卷名称并录入题目')
  const ids: string[] = []
  parsed.value.forEach((p) => { const q: Question = { id: uid(), paper: paperName.value, type: p.type, point: p.point, difficulty: '中等', score: 5, stem: p.stem, options: [], answer: p.answer, analysis: '' }; studentStore.questions.push(q); ids.push(q.id) })
  studentStore.papers.push({ id: uid(), classId: 'c1', name: paperName.value, subject: '综合', date: Date.now(), ids })
  uploadOpen.value = false; paperText.value = ''; paperName.value = ''; toast('试卷与题目已保存')
}
</script>

<style scoped>
.stem { max-width: 340px; white-space: normal; }
.parsed { max-height: 180px; overflow-y: auto; background: #f8fafc; border-radius: 8px; padding: 10px; margin-top: 10px; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
</style>
