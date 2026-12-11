<template>
  <StudentShell title="知识库">
    <div class="page-head"><div><div class="page-title">我的知识库</div><div class="page-sub">按课程-章节-知识点浏览学习资料</div></div><button class="btn btn-primary" @click="addOpen=true">+ 添加内容</button></div>
    <div class="kb-stats">
      <div v-for="s in stats" :key="s.label" class="card stat"><div class="label">{{ s.label }}</div><div class="num">{{ s.value }}</div></div>
    </div>
    <div class="kb-layout" style="margin-top:16px">
      <div class="card">
        <div class="card-head"><span class="card-title">课程目录</span></div>
        <div class="card-body" style="padding:8px">
          <div v-for="course in studentStore.kb.courses" :key="course.id">
            <div class="node course" @click="toggle(course.id)"><span>{{ open[course.id]?'▾':'▸' }} 📚 {{ course.name }}</span></div>
            <div v-if="open[course.id]">
              <div v-for="ch in chaptersOf(course.name)" :key="ch.id">
                <div class="node chapter" @click="toggle(ch.id)"><span>{{ open[ch.id]?'▾':'▸' }} 📖 {{ ch.name }}</span></div>
                <div v-if="open[ch.id]">
                  <div v-for="cat in catsOf(ch.name)" :key="cat.id" class="node point" :class="{active:catId===cat.id}" @click="catId=cat.id"><span>● {{ cat.name }}</span></div>
                </div>
              </div>
            </div>
          </div>
          <button class="btn btn-sm" style="margin:8px" @click="newCourse">+ 新建课程</button>
        </div>
      </div>
      <div class="card" style="min-width:0">
        <div class="card-head"><span class="card-title">{{ currentCat?.name ?? '全部资料' }}</span><div class="row"><select v-model="typeFilter" class="select" style="width:120px"><option value="all">全部类型</option><option>outline</option><option>slides</option><option>video</option><option>exam</option></select><span class="small muted">{{ paged.length }} 条</span></div></div>
        <div class="card-body">
          <div v-for="m in paged" :key="m.id" class="doc" @click="openDoc(m)">
            <div class="doc-ico" :class="m.type">{{ typeIcon(m.type) }}</div>
            <div style="flex:1"><div class="strong">{{ m.name }}</div><div class="small muted">{{ m.cat }} · {{ m.size }} · {{ fmtDate(m.date) }}</div></div>
            <span class="tag">{{ typeName(m.type) }}</span>
          </div>
          <div v-if="!paged.length" class="empty">该知识点下暂无资料</div>
          <div class="pager"><button class="btn btn-sm" :disabled="page<=1" @click="page--">上一页</button><span class="small">{{ page }} / {{ totalPages }}</span><button class="btn btn-sm" :disabled="page>=totalPages" @click="page++">下一页</button></div>
        </div>
      </div>
    </div>

    <div v-if="addOpen" class="modal-mask" @click.self="addOpen=false"><div class="modal"><div class="modal-head"><span>添加内容</span><span class="x" @click="addOpen=false">×</span></div><div class="modal-body">
      <div class="tabs"><span v-for="t in addTabs" :key="t.key" class="tab" :class="{active:addTab===t.key}" @click="addTab=t.key">{{ t.name }}</span></div>
      <div class="field"><label>归属知识点</label><select v-model="addForm.cat" class="select"><option v-for="c in studentStore.kb.cats" :key="c.id" :value="c.name">{{ c.name }}</option></select></div>
      <div class="field" style="margin-top:12px" v-if="addTab==='text'"><label>标题</label><input v-model="addForm.name" class="input" /></div>
      <div class="field" style="margin-top:12px" v-if="addTab==='text'"><label>粘贴文本</label><textarea v-model="addForm.content" class="textarea" style="min-height:120px"></textarea></div>
      <div class="field" style="margin-top:12px" v-if="addTab==='file'"><label>文件名</label><input v-model="addForm.name" class="input" placeholder="选择本地文件后填写名称" /><input type="file" style="margin-top:8px" @change="onFile" /></div>
      <div class="field" style="margin-top:12px" v-if="addTab==='link'"><label>地址</label><input v-model="addForm.link" class="input" placeholder="https://..." /></div>
      <div class="field" style="margin-top:12px" v-if="addTab==='link'"><label>标题</label><input v-model="addForm.name" class="input" /></div>
    </div><div class="modal-foot"><button class="btn" @click="addOpen=false">取消</button><button class="btn btn-primary" @click="saveAdd">确认上传</button></div></div></div>
    <div v-if="viewing" class="modal-mask" @click.self="viewing=null"><div class="modal"><div class="modal-head"><span>{{ viewing.name }}</span><span class="x" @click="viewing=null">×</span></div><div class="modal-body"><video v-if="viewing.type==='video'" controls style="width:100%" src="https://www.w3schools.com/html/mov_bbb.mp4"></video><p style="margin-top:12px">{{ viewing.content }}</p></div><div class="modal-foot"><button class="btn" @click="viewing=null">关闭</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </StudentShell>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, fmtDate, type Material } from '@/stores/demoData'

const open = reactive<Record<string, boolean>>({ k1: true })
const catId = ref(''); const typeFilter = ref('all'); const page = ref(1); const size = 5
const chaptersOf = (course: string) => studentStore.kb.chapters.filter((c) => c.course === course)
const catsOf = (chapter: string) => studentStore.kb.cats.filter((c) => c.chapter === chapter)
const currentCat = computed(() => studentStore.kb.cats.find((c) => c.id === catId.value))
const filtered = computed(() => studentStore.kb.mats.filter((m) => (!catId.value || m.cat === currentCat.value?.name) && (typeFilter.value === 'all' || m.type === typeFilter.value)))
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size)))
const paged = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
const stats = computed(() => [
  { label: '课程', value: studentStore.kb.courses.length }, { label: '章节', value: studentStore.kb.chapters.length },
  { label: '知识点', value: studentStore.kb.cats.length }, { label: '资料', value: studentStore.kb.mats.length },
])
const toggle = (id: string) => { open[id] = !open[id] }
const typeName = (t: string) => ({ outline: '大纲', slides: '课件', video: '视频', exam: '试卷' }[t] ?? t)
const typeIcon = (t: string) => ({ outline: '📋', slides: '📊', video: '🎬', exam: '📝' }[t] ?? '📄')

const addOpen = ref(false); const addTab = ref('text'); const tip = ref('')
const addTabs = [{ key: 'text', name: '粘贴文本' }, { key: 'file', name: '上传文件' }, { key: 'link', name: '网页链接' }]
const addForm = reactive({ name: '', cat: studentStore.kb.cats[0]?.name ?? '', content: '', link: '' })
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const newCourse = () => { studentStore.kb.courses.push({ id: uid(), name: '新课程' + studentStore.kb.courses.length }); toast('课程已创建') }
const onFile = (e: Event) => { const f = (e.target as HTMLInputElement).files?.[0]; if (f && !addForm.name) addForm.name = f.name }
const saveAdd = () => {
  if (!addForm.name) return toast('请填写标题或文件名')
  studentStore.kb.mats.push({ id: uid(), cat: addForm.cat, type: addTab.value === 'link' ? 'outline' : 'slides', name: addForm.name, size: '256 KB', date: Date.now(), content: addForm.content || addForm.link })
  addOpen.value = false; addForm.name = ''; addForm.content = ''; addForm.link = ''; toast('内容已加入知识库')
}
const viewing = ref<Material | null>(null)
const openDoc = (m: Material) => { viewing.value = m }
</script>

<style scoped>
.kb-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
.kb-layout { display: grid; grid-template-columns: 280px 1fr; gap: 16px; align-items: start; }
.node { padding: 7px 8px; border-radius: 6px; cursor: pointer; font-size: 13px; }
.node:hover { background: #f8fafc; } .node.course { font-weight: 600; color: var(--ink); } .node.chapter { padding-left: 18px; } .node.point { padding-left: 34px; }
.node.active { background: #f5f3ff; color: #6d28d9; }
.doc { display: flex; align-items: center; gap: 12px; padding: 11px 0; border-bottom: 1px solid var(--line); cursor: pointer; }
.doc:hover .strong { color: var(--primary); }
.doc-ico { width: 36px; height: 36px; border-radius: 9px; display: grid; place-items: center; background: #f1f5f9; font-size: 17px; }
.doc-ico.video { background: #f5f3ff; } .doc-ico.slides { background: #ecfdf5; } .doc-ico.exam { background: #fffbeb; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .kb-layout { grid-template-columns: 1fr; } .kb-stats { grid-template-columns: repeat(2, 1fr); } }
</style>
