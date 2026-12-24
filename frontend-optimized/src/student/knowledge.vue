<template>
  <StudentShell title="知识库">
    <template #topbar-main>
      <div class="kb-search">
        <svg class="search-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
        <input v-model="globalKw" class="input" placeholder="搜索知识点或资料名称" />
      </div>
    </template>
  <div class="page-root">

    <div class="kb-layout">
      <aside class="kb-side">
        <div class="side-head"><span>课程知识库</span><button @click="openName('course')">+ 新建课程</button></div>
        <nav class="cat-nav">
          <template v-for="course in studentStore.kb.courses" :key="course.id">
            <div class="cat-item lv-course" :class="{ active: catId === course.id }" @click="toggle(course.id)">
              <span class="tw">{{ open[course.id] ? '▾' : '▸' }}</span><span class="t"><SvgIcon name="book" :size="14" class="cat-ico" />{{ course.name }}</span>
              <span class="count">{{ chaptersOf(course).length }}</span>
              <span class="ops"><span class="op-btn" title="新建章节" @click.stop="openName('chapter', course.id)"><SvgIcon name="plus" :size="13" /></span><span class="op-btn" title="重命名" @click.stop="renameNode('course', course.id, course.name)"><SvgIcon name="edit" :size="13" /></span><span class="op-btn op-danger" title="删除" @click.stop="removeNode('course', course.id)"><SvgIcon name="trash" :size="13" /></span></span>
            </div>
            <template v-if="open[course.id]">
              <template v-for="ch in chaptersOf(course)" :key="ch.id">
                <div class="cat-item lv-chapter" :class="{ active: catId === ch.id }" @click="toggle(ch.id)">
                  <span class="tw">{{ open[ch.id] ? '▾' : '▸' }}</span><span class="t"><SvgIcon name="file" :size="14" class="cat-ico" />{{ ch.name }}</span>
                  <span class="count">{{ catsOf(ch).length }}</span>
                  <span class="ops"><span class="op-btn" title="新建知识点" @click.stop="openName('point', ch.id)"><SvgIcon name="plus" :size="13" /></span><span class="op-btn" title="重命名" @click.stop="renameNode('chapter', ch.id, ch.name)"><SvgIcon name="edit" :size="13" /></span><span class="op-btn op-danger" title="删除" @click.stop="removeNode('chapter', ch.id)"><SvgIcon name="trash" :size="13" /></span></span>
                </div>
                <template v-if="open[ch.id]">
                  <div v-for="cat in catsOf(ch)" :key="cat.id" class="cat-item lv-point" :class="{ active: catId === cat.id }" @click="catId = cat.id">
                    <span class="tw">●</span><span class="t">{{ cat.name }}</span><span class="count">{{ matsOf(cat.name).length }}</span>
                    <span class="ops"><span class="op-btn" title="重命名" @click.stop="renameNode('point', cat.id, cat.name)"><SvgIcon name="edit" :size="13" /></span><span class="op-btn op-danger" title="删除" @click.stop="removeNode('point', cat.id)"><SvgIcon name="trash" :size="13" /></span></span>
                  </div>
                  <div class="cat-add" @click="openName('point', ch.id)">＋ 新建知识点</div>
                </template>
              </template>
              <div class="cat-add lv-add-chapter" @click="openName('chapter', course.id)">＋ 新建章节</div>
            </template>
          </template>
        </nav>
        <div class="side-summary">共 {{ studentStore.kb.courses.length }} 门课程 · {{ studentStore.kb.chapters.length }} 个章节 · {{ studentStore.kb.cats.length }} 个知识点</div>
      </aside>

      <main class="kb-main">
        <div class="kb-toolbar">
          <div class="crumb">课程知识库 / <b>{{ currentCat?.name ?? '全部资料' }}</b></div>
          <div class="tools">
            <input v-model="docKw" class="input search" placeholder="筛选资料" />
            <button class="btn btn-primary" @click="addOpen = true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4m0 0L8 8m4-4 4 4" /><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></svg>上传资料</button>
            <button class="btn btn-ghost" @click="openName('course')">新建课程</button>
            <input ref="fileInput" type="file" hidden accept=".pdf,.ppt,.pptx,.doc,.docx,.mp4,.txt,.md" @change="onFile" />
          </div>
        </div>

        <div class="stat-cards">
          <div v-for="s in stats" :key="s.label" class="stat-card"><div class="num">{{ s.value }}</div><div class="lbl">{{ s.label }}</div></div>
        </div>

        <div class="section">
          <h2>资料列表 <span class="badge">{{ filtered.length }} 份资料</span></h2>
          <div class="table-card">
            <table class="doc-table">
              <thead><tr><th>名称</th><th>类型</th><th>大小</th><th>上传时间</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="m in paged" :key="m.id">
                  <td><div class="name">{{ m.name }}</div><div class="sub">{{ pathOf(m.cat) }}</div></td>
                  <td><span class="type-tag" :class="m.type">{{ typeName(m.type) }}</span></td>
                  <td>{{ m.size }}</td><td>{{ fmtDate(m.date) }}</td>
                  <td><span class="op"><span @click="openDoc(m)">查看</span><span class="danger" @click="removeMat(m.id)">删除</span></span></td>
                </tr>
                <tr v-if="!paged.length"><td colspan="5"><div class="empty-note">该知识点下暂无资料</div></td></tr>
              </tbody>
            </table>
            <div class="pager"><span>共 {{ filtered.length }} 条 · 第 {{ page }} / {{ totalPages }} 页</span><div class="pages"><button :disabled="page<=1" @click="page--">上一页</button><button v-for="p in totalPages" :key="p" :class="{cur:p===page}" @click="page=p">{{ p }}</button><button :disabled="page>=totalPages" @click="page++">下一页</button></div></div>
          </div>
        </div>

        <div class="section">
          <h2>资料卡片 <span class="badge">资料归属到具体知识点 · 视频可播放示例</span></h2>
          <div class="doc-grid">
            <div v-for="m in paged" :key="m.id" class="doc-card" :class="{ vcard: m.type === 'video' }" @click="openDoc(m)">
              <template v-if="m.type === 'video'">
                <div class="vthumb"><div class="poster-fallback"><SvgIcon name="video" :size="28" /></div><span class="vmark">▶</span><span class="vdur">{{ durationOf(m) }}</span></div>
                <div class="vbody"><div class="doc-card-top"><span class="doc-ic"><SvgIcon name="video" :size="16" /></span><span class="type-tag video">视频</span></div><div class="doc-card-name">{{ m.name }}</div><div class="doc-card-meta">{{ pathOf(m.cat) }} · {{ m.size }}</div></div>
              </template>
              <template v-else>
                <div class="doc-card-top"><span class="doc-ic"><SvgIcon :name="typeIcon(m.type)" :size="16" /></span><span class="type-tag" :class="m.type">{{ typeName(m.type) }}</span></div>
                <div class="doc-card-name">{{ m.name }}</div><div class="doc-card-meta">{{ pathOf(m.cat) }} · {{ m.size }}</div>
                <div class="doc-card-op"><span>查看</span><span class="danger" @click.stop="removeMat(m.id)">删除</span></div>
              </template>
            </div>
            <div class="doc-add" @click="addOpen = true"><span class="plus">＋</span><span>添加资料到当前知识点</span></div>
          </div>
        </div>

        <div class="add-panel">
          <h3>添加内容</h3>
          <div class="tabs"><button v-for="t in addTabs" :key="t.key" class="tab" :class="{active:addTab===t.key}" @click="addTab=t.key">{{ t.name }}</button></div>
          <div class="panel" :class="{active:addTab==='text'}">
            <textarea v-model="addForm.content" class="paste" placeholder="把教学大纲、课件要点或考试说明粘贴到这里，会作为一份资料归入当前知识点。"></textarea>
            <div class="row"><select v-model="addForm.type" class="input"><option value="outline">教学大纲</option><option value="slides">课件</option><option value="video">视频</option><option value="exam">考试要求</option></select><button class="btn btn-primary" @click="saveAdd">加入该知识点</button></div>
          </div>
          <div class="panel" :class="{active:addTab==='file'}">
            <div class="drop" @click="fileInput?.click()"><b>点击选择文件，或将文件拖到此处</b><div class="file-hint">支持 PDF / PPT / DOC / MP4 / TXT / MD，加入当前知识点</div></div>
            <input ref="dropInput" type="file" hidden @change="onFile" />
          </div>
          <div class="panel" :class="{active:addTab==='link'}">
            <div class="url-row"><input v-model="addForm.link" class="input" placeholder="https:// 输入课程资料或视频链接" /><select v-model="addForm.type" class="input" style="width:130px;flex:none"><option value="video">视频</option><option value="slides">课件</option><option value="outline">教学大纲</option><option value="exam">考试要求</option></select><button class="btn btn-primary" @click="saveAdd">链接入库</button></div>
          </div>
        </div>
      </main>
    </div>

    <div class="kmodal" :class="{show:nameOpen}"><div class="box"><h3>{{ nameTitle }}</h3><p class="sub">{{ nameSub }}</p><label>名称</label><input v-model="nameValue" class="input" placeholder="请输入名称" /><div class="row"><button class="btn btn-ghost" @click="nameOpen=false">取消</button><button class="btn btn-primary" @click="saveName">保存</button></div></div></div>

    <div class="kmodal" :class="{show:addOpen}"><div class="box"><h3>上传资料</h3><p class="sub">资料将归档到课程下某个章节的具体知识点</p><label>资料名称</label><input v-model="addForm.name" class="input" placeholder="留空则使用文件名" /><label>资料类型</label><select v-model="addForm.type" class="input"><option value="outline">教学大纲</option><option value="slides">课件</option><option value="video">视频</option><option value="exam">考试要求</option></select><label>所属知识点（课程 / 章节 / 知识点）</label><select v-model="addForm.cat" class="input"><option v-for="c in studentStore.kb.cats" :key="c.id" :value="c.name">{{ c.name }}</option></select><label>文件</label><input ref="modalFileInput" type="file" class="input" accept=".pdf,.ppt,.pptx,.doc,.docx,.mp4,.txt,.md" @change="onFile" /><div class="row"><button class="btn btn-ghost" @click="addOpen=false">取消</button><button class="btn btn-primary" @click="saveAdd">确认上传</button></div></div></div>

    <div class="video-mask" :class="{show:!!viewing}"><div class="video-box"><div class="vb-head"><span>{{ viewing?.name ?? '视频资料' }}</span><button @click="closeVideo">&times;</button></div><video id="vbPlayer" controls playsinline :poster="viewing?.coverUrl || undefined" :src="videoSrc">您的浏览器不支持在线播放。</video><div class="vb-foot">{{ viewing?.content || '视频资料来自知识库' }}</div></div></div>

    <div class="toast" :class="{show:!!tip}">{{ tip }}</div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
    </div>
  </StudentShell>

</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import StudentShell from '@/components/StudentShell.vue'
import { studentStore, uid, fmtDate, type Material } from '@/stores/demoData'
import { eduApi, getBlob } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const err = ref('')
const globalKw = ref(''); const docKw = ref(''); const catId = ref(''); const typeFilter = ref('all')
const page = ref(1); const size = 8
const open = reactive<Record<string, boolean>>({})
const fileInput = ref<HTMLInputElement | null>(null)
const dropInput = ref<HTMLInputElement | null>(null)
const chaptersOf = (course: { id: string; name: string }) => studentStore.kb.chapters.filter((c) => c.course === course.id || c.course === course.name)
const catsOf = (chapter: { id: string; name: string }) => studentStore.kb.cats.filter((c) => c.chapter === chapter.id || c.chapter === chapter.name)
const matsOf = (cat: string) => studentStore.kb.mats.filter((m) => m.cat === cat && (!m.classId || m.classId === studentStore.currentUser.id))
const pathOf = (idOrName: string) => {
  const cat = studentStore.kb.cats.find((c) => c.id === idOrName || c.name === idOrName)
  if (!cat) return '—'
  const ch = studentStore.kb.chapters.find((x) => x.name === cat.chapter || x.id === cat.chapter)
  const co = ch ? studentStore.kb.courses.find((x) => x.name === ch.course || x.id === ch.course) : null
  return [co?.name, ch?.name, cat.name].filter(Boolean).join(' / ')
}
const currentCat = computed(() => studentStore.kb.cats.find((c) => c.id === catId.value))
const filtered = computed(() => studentStore.kb.mats.filter((m) => {
  const kw = (globalKw.value || docKw.value).trim().toLowerCase()
  const owns = !m.classId || m.classId === studentStore.currentUser.id
  return owns && (!catId.value || m.cat === currentCat.value?.name) && (typeFilter.value === 'all' || m.type === typeFilter.value) && (!kw || m.name.toLowerCase().includes(kw) || m.cat.toLowerCase().includes(kw) || pathOf(m.cat).toLowerCase().includes(kw))
}))
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size)))
const paged = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
const stats = computed(() => [
  { label: '课程', value: studentStore.kb.courses.length }, { label: '章节', value: studentStore.kb.chapters.length },
  { label: '知识点', value: studentStore.kb.cats.length }, { label: '资料', value: studentStore.kb.mats.length },
])
const toggle = (id: string) => { open[id] = !open[id]; if (studentStore.kb.cats.some((c) => c.id === id)) catId.value = id }
const typeName = (t: string) => ({ outline: '大纲', slides: '课件', video: '视频', exam: '试卷' }[t] ?? t)
const typeIcon = (t: string) => ({ outline: 'outline', slides: 'slides', video: 'video', exam: 'exam' }[t] ?? 'doc')

const addOpen = ref(false); const addTab = ref('text'); const tip = ref('')
const addTabs = [{ key: 'text', name: '粘贴文本' }, { key: 'file', name: '上传文件' }, { key: 'link', name: '网页链接' }]
const addForm = reactive({ name: '', cat: studentStore.kb.cats[0]?.name ?? '', type: 'slides', content: '', link: '' })
const addFile = ref<File | null>(null)
const modalFileInput = ref<HTMLInputElement | null>(null)
const formatSize = (bytes: number) => bytes >= 1024 * 1024
  ? `${(bytes / 1024 / 1024).toFixed(1)} MB`
  : `${Math.max(1, Math.round(bytes / 1024))} KB`
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const onFile = (e: Event) => {
  const f = (e.target as HTMLInputElement).files?.[0] ?? null
  addFile.value = f
  if (!f) return
  if (!addForm.name) addForm.name = f.name
  if (f.type.startsWith('video/') || /\.(mp4|webm|ogg|mov|m4v)$/i.test(f.name)) addForm.type = 'video'
}
const clearFileInputs = () => {
  addFile.value = null
  if (fileInput.value) fileInput.value.value = ''
  if (dropInput.value) dropInput.value.value = ''
  if (modalFileInput.value) modalFileInput.value.value = ''
}
const saveAdd = async () => {
  if (!addForm.name) return toast('请填写标题或文件名')
  const classId = studentStore.currentUser.id
  if (!classId) return toast('请先登录后再上传资料')
  err.value = ''
  try {
    const saved: any = await eduApi.addMaterial({ classId, cat: addForm.cat, type: addForm.type, name: addForm.name, size: addFile.value ? formatSize(addFile.value.size) : (addForm.link ? '链接' : '—'), date: String(Date.now()), content: addForm.content || addForm.link, video: addForm.link || '', published: 0 })
    const materialId = saved?.id ?? saved?.data?.id
    if (!materialId) throw new Error('资料创建失败')
    if (addFile.value) await eduApi.uploadMaterialFile(addFile.value, materialId)
    await connectBackend(); addOpen.value = false; addForm.name = ''; addForm.content = ''; addForm.link = ''; clearFileInputs(); toast('内容已加入知识库')
  } catch (e: any) { err.value = e?.message || '添加失败' }
}
const removeMat = async (id: string) => {
  err.value = ''
  try { await eduApi.deleteMaterial(id); await connectBackend(); toast('资料已删除') }
  catch (e: any) { err.value = e?.message || '删除失败' }
}
const viewing = ref<Material | null>(null)
const videoSrc = ref('')
let videoObjectUrl = ''
const durationOf = (m: Material) => {
  const s = Number((m as any).durationSec || 0)
  if (!s) return (m as any).dur || '视频'
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
const closeVideo = () => {
  viewing.value = null
  videoSrc.value = ''
  if (videoObjectUrl) URL.revokeObjectURL(videoObjectUrl)
  videoObjectUrl = ''
}
const openDoc = async (m: Material) => {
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

const nameOpen = ref(false); const nameMode = ref<'course' | 'chapter' | 'point'>('course'); const nameTarget = ref(''); const nameValue = ref(''); const nameTitle = computed(() => ({ course: '新建课程', chapter: '新建章节', point: '新建知识点' }[nameMode.value]))
const nameSub = computed(() => nameMode.value === 'course' ? '课程是知识库的最高层级，例如「数据结构」' : nameMode.value === 'chapter' ? '章节隶属于课程，例如「第 2 章 线性表」' : '知识点隶属于章节，例如「顺序表与链表」')
const openName = (mode: 'course' | 'chapter' | 'point', target = '') => { nameMode.value = mode; nameTarget.value = target; nameValue.value = ''; nameOpen.value = true }
const renameNode = (mode: 'course' | 'chapter' | 'point', id: string, name: string) => { nameMode.value = mode; nameTarget.value = id; nameValue.value = name; nameOpen.value = true }
const saveName = () => { nameOpen.value = false; toast('知识库目录由教师端维护，学生端仅可浏览') }
const removeNode = (_mode: 'course' | 'chapter' | 'point', _id: string) => { toast('知识库目录由教师端维护，学生端仅可浏览') }
</script>

<style scoped src="@/styles/student/knowledge.css"></style>
