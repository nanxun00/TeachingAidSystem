<template>
  <TeacherShell title="知识库">
    <div class="page-head">
      <div><div class="page-title">知识库管理</div><div class="page-sub">课程 → 章节 → 知识点三级结构，可同步独立副本到本班学生</div></div>
      <div class="row"><select v-model="clsId" class="select" style="width:180px"><option v-for="c in teacherStore.classes" :key="c.id" :value="c.id">{{ c.name }}</option></select><button class="btn btn-primary" @click="addMat">+ 上传资料</button><button class="btn" @click="publish">同步到本班学生</button></div>
    </div>

    <div class="kb-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">分类目录</span><button class="btn btn-sm" @click="addNode='course'">+ 课程</button></div>
        <div class="card-body" style="padding:8px">
          <div v-for="course in courses" :key="course.id">
            <div class="node course" @click="toggle(course.id)"><span>{{ open[course.id] ? '▾' : '▸' }} 📚 {{ course.name }}</span><button class="x" @click.stop="removeNode('course', course.id)">×</button></div>
            <div v-if="open[course.id]">
              <div v-for="ch in chaptersOf(course)" :key="ch.id">
                <div class="node chapter" @click="toggle(ch.id)"><span>{{ open[ch.id] ? '▾' : '▸' }} 📖 {{ ch.name }}</span><button class="x" @click.stop="removeNode('chapter', ch.id)">×</button></div>
                <div v-if="open[ch.id]">
                  <div v-for="cat in catsOf(ch)" :key="cat.id" class="node point" :class="{active:catId===cat.id}" @click="catId=cat.id">
                    <span>● {{ cat.name }}</span><button class="x" @click.stop="removeNode('cat', cat.id)">×</button>
                  </div>
                  <div class="add-link" @click="addNode='cat'; parentId=ch.id">+ 新增知识点</div>
                </div>
              </div>
              <div class="add-link" @click="addNode='chapter'; parentId=course.id">+ 新增章节</div>
            </div>
          </div>
          <div class="small muted" style="padding:8px">已选知识点：{{ currentCat?.name ?? '全部' }}</div>
        </div>
      </div>

      <div class="card" style="min-width:0">
        <div class="card-head"><span class="card-title">资料列表</span><div class="tabs" style="margin:0;border:none"><span v-for="t in tabs" :key="t.key" class="tab" :class="{active:type===t.key}" @click="type=t.key">{{ t.name }}</span></div></div>
        <div class="table-wrap"><table><thead><tr><th>名称</th><th>类型</th><th>所属知识点</th><th>大小</th><th>日期</th><th>操作</th></tr></thead><tbody>
          <tr v-for="m in filteredMats" :key="m.id"><td>{{ m.name }}</td><td><span class="tag" :class="typeClass(m.type)">{{ typeName(m.type) }}</span></td><td>{{ m.cat }}</td><td>{{ m.size }}</td><td>{{ fmtDate(m.date) }}</td><td><a @click="viewMat(m)">查看</a><a @click="editMat(m)">编辑</a><a class="danger" @click="removeMat(m.id)">删除</a></td></tr>
        </tbody></table></div>
        <div v-if="!filteredMats.length" class="empty">该分类下暂无资料</div>
      </div>
    </div>

    <div v-if="addNode" class="modal-mask" @click.self="addNode=''"><div class="modal" style="max-width:440px"><div class="modal-head"><span>新增{{ addNode==='course'?'课程':addNode==='chapter'?'章节':'知识点' }}</span><span class="x" @click="addNode=''">×</span></div><div class="modal-body"><div class="field"><label>名称</label><input v-model="nodeName" class="input" /></div></div><div class="modal-foot"><button class="btn" @click="addNode=''">取消</button><button class="btn btn-primary" @click="saveNode">保存</button></div></div></div>
    <div v-if="matForm" class="modal-mask" @click.self="matForm=null"><div class="modal"><div class="modal-head"><span>{{ matForm.id?'编辑资料':'上传资料' }}</span><span class="x" @click="matForm=null">×</span></div><div class="modal-body"><div class="form-grid"><div class="field"><label>资料名称</label><input v-model="matForm.name" class="input" /></div><div class="field"><label>类型</label><select v-model="matForm.type" class="select"><option v-for="t in tabs.filter(x=>x.key!=='all')" :key="t.key" :value="t.key">{{ t.name }}</option></select></div></div><div class="field" style="margin-top:12px"><label>所属知识点</label><select v-model="matForm.cat" class="select"><option v-for="c in teacherStore.cats" :key="c.id" :value="c.name">{{ c.name }}</option></select></div><div class="field" style="margin-top:12px"><label>内容摘要</label><textarea v-model="matForm.content" class="textarea"></textarea></div><div class="field" style="margin-top:12px"><label>上传文件（可选）</label><input type="file" class="input" accept=".pdf,.ppt,.pptx,.doc,.docx,.mp4,.txt,.md" @change="onMatFile" /><span class="small muted">保存后文件字节写入 MySQL，同步学生时一并复制。</span></div></div><div class="modal-foot"><button class="btn" @click="matForm=null">取消</button><button class="btn btn-primary" @click="saveMat">保存</button></div></div></div>
    <div v-if="viewing" class="modal-mask" @click.self="closeVideo"><div class="modal"><div class="modal-head"><span>{{ viewing.name }}</span><span class="x" @click="closeVideo">×</span></div><div class="modal-body"><p>{{ viewing.content }}</p><video v-if="viewing.type === 'video' && videoSrc" class="view-video" controls playsinline :src="videoSrc"></video><div v-else-if="viewing.video" class="small muted" style="margin-top:12px">视频地址：{{ viewing.video }}</div></div><div class="modal-foot"><button class="btn" @click="closeVideo">关闭</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
    <div v-if="err" class="toast" style="background:#b91c1c">{{ err }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore, fmtDate, type Material } from '@/stores/demoData'
import { eduApi, getBlob } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const clsId = ref(teacherStore.classes[0]?.id ?? 'c1')
const open = reactive<Record<string, boolean>>({})
const catId = ref(''); const tip = ref(''); const err = ref('')
const type = ref('all')
const courses = computed(() => teacherStore.courses.filter((c) => c.classId === clsId.value))
const chaptersOf = (course: { id: string; name: string }) => teacherStore.chapters.filter((c) => c.classId === clsId.value && (c.course === course.id || c.course === course.name))
const catsOf = (chapter: { id: string; name: string }) => teacherStore.cats.filter((c) => c.classId === clsId.value && (c.chapter === chapter.id || c.chapter === chapter.name || c.chapterId === chapter.id))
const currentCat = computed(() => teacherStore.cats.find((c) => c.id === catId.value))
const filteredMats = computed(() => teacherStore.materials.filter((m) => m.classId === clsId.value && (!catId.value || m.cat === currentCat.value?.name) && (type.value === 'all' || m.type === type.value)))
const toggle = (id: string) => { open[id] = !open[id] }
const tabs = [ { key: 'all', name: '全部' }, { key: 'outline', name: '大纲' }, { key: 'slides', name: '课件' }, { key: 'video', name: '视频' }, { key: 'exam', name: '试卷' } ]
const typeName = (t: string) => ({ outline: '大纲', slides: '课件', video: '视频', exam: '试卷' }[t] ?? t)
const typeClass = (t: string) => ({ outline: 'tag-blue', slides: 'tag-green', video: 'tag-purple', exam: 'tag-orange' }[t] ?? '')
const refresh = async () => {
  await connectBackend()
  if (teacherStore.classes.length && !teacherStore.classes.some((c) => c.id === clsId.value)) clsId.value = teacherStore.classes[0].id
}
onMounted(async () => {
  await refresh()
  courses.value.forEach((c) => {
    open[c.id] = true
    chaptersOf(c).forEach((ch) => { open[ch.id] = true })
  })
})

const addNode = ref(''); const nodeName = ref(''); const parentId = ref('')
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const saveNode = async () => {
  if (!nodeName.value) return toast('请输入名称')
  err.value = ''
  try {
    if (addNode.value === 'course') await eduApi.addCourse({ classId: clsId.value, name: nodeName.value })
    else if (addNode.value === 'chapter') { const p = teacherStore.courses.find((c) => c.id === parentId.value); if (p) await eduApi.addChapter({ classId: clsId.value, course: p.name, name: nodeName.value }) }
    else { const p = teacherStore.chapters.find((c) => c.id === parentId.value); if (p) await eduApi.addPoint({ classId: clsId.value, chapter: p.name, name: nodeName.value }) }
    await refresh(); nodeName.value = ''; addNode.value = ''; toast('已新增')
  } catch (e: any) { err.value = e?.message || '新增失败' }
}
const removeNode = async (kind: string, id: string) => {
  err.value = ''
  try {
    if (kind === 'course') await eduApi.deleteCourse(id)
    else if (kind === 'chapter') await eduApi.deleteChapter(id)
    else await eduApi.deletePoint(id)
    await refresh(); toast('已删除')
  } catch (e: any) { err.value = e?.message || '删除失败' }
}
const matForm = ref<Material | null>(null); const viewing = ref<Material | null>(null)
const matFile = ref<File | null>(null)
const videoSrc = ref('')
let videoObjectUrl = ''
const onMatFile = (e: Event) => {
  const file = (e.target as HTMLInputElement).files?.[0] ?? null
  matFile.value = file
  if (!file) return
  if (!matForm.value?.name) matForm.value!.name = file.name
  if (file.type.startsWith('video/')) matForm.value!.type = 'video'
  else if (file.type.includes('pdf')) matForm.value!.type = 'slides'
}
const closeVideo = () => {
  viewing.value = null
  videoSrc.value = ''
  if (videoObjectUrl) URL.revokeObjectURL(videoObjectUrl)
  videoObjectUrl = ''
}
const addMat = () => { matFile.value = null; matForm.value = reactive({ id: '', classId: clsId.value, cat: currentCat.value?.name ?? teacherStore.cats[0]?.name ?? '', type: 'slides', name: '', size: '1.0 MB', date: Date.now(), content: '' }) }
const editMat = (m: Material) => { matFile.value = null; matForm.value = reactive({ ...m }) }
const saveMat = async () => {
  if (!matForm.value?.name) return toast('请输入资料名称')
  err.value = ''
  const f = matForm.value
  const body: any = { classId: f.classId, cat: f.cat, type: f.type, name: f.name, size: f.size, date: String(f.date ?? Date.now()), content: f.content, video: f.video, published: 0 }
  try {
    let materialId = f.id
    if (materialId) {
      await eduApi.updateMaterial(materialId, body)
    } else {
      const saved: any = await eduApi.addMaterial(body)
      materialId = saved?.id ?? saved?.data?.id
      if (!materialId) throw new Error('资料创建失败')
    }
    if (matFile.value) {
      await eduApi.uploadMaterialFile(matFile.value, materialId)
    }
    await refresh(); matForm.value = null; matFile.value = null; toast('资料已保存')
  } catch (e: any) { err.value = e?.message || '保存失败' }
}
const removeMat = async (id: string) => {
  err.value = ''
  try { await eduApi.deleteMaterial(id); await refresh(); toast('已删除资料') }
  catch (e: any) { err.value = e?.message || '删除失败' }
}
const viewMat = async (m: Material) => {
  closeVideo()
  viewing.value = m
  if (m.type !== 'video') return
  if (m.video && /^https?:\/\//i.test(m.video)) {
    videoSrc.value = m.video
    return
  }
  try {
    const blob = await getBlob(`/edu/materials/${m.id}/file`)
    videoObjectUrl = URL.createObjectURL(blob)
    videoSrc.value = videoObjectUrl
    err.value = ''
  } catch (e: any) { err.value = e?.message || '视频加载失败' }
}
const publish = async () => {
  err.value = ''
  try { await eduApi.syncStudents({ classId: clsId.value }); await refresh(); toast('已排队，系统空闲时同步课程 / 章节 / 知识点 / 资料到本班学生') }
  catch (e: any) { err.value = e?.message || '同步失败' }
}
</script>

<style scoped>
.kb-layout { display: grid; grid-template-columns: 300px 1fr; gap: 16px; align-items: start; }
.node { display: flex; justify-content: space-between; align-items: center; padding: 7px 8px; border-radius: 6px; cursor: pointer; font-size: 13px; }
.node:hover { background: #f8fafc; } .node.course { font-weight: 600; color: var(--ink); } .node.chapter { padding-left: 18px; } .node.point { padding-left: 34px; }
.node.active { background: #eff6ff; color: var(--primary); }
.add-link { padding: 5px 8px 5px 34px; color: var(--primary); font-size: 12px; cursor: pointer; }
.x { opacity: 0; border: none; background: none; cursor: pointer; color: var(--danger); font-size: 16px; }
.node:hover .x { opacity: 1; }
td a { margin-right: 12px; }
.view-video { width: 100%; max-height: 420px; margin-top: 12px; border-radius: 10px; background: #000; }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .kb-layout { grid-template-columns: 1fr; } }
</style>

<style scoped src="@/styles/teacher/knowledge.css"></style>
