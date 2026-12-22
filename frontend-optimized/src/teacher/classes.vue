<template>
  <TeacherShell title="班级学生">
    <div class="page-head"><div><div class="page-title">班级与学生管理</div><div class="page-sub">共 {{ teacherStore.classes.length }} 个班级 · {{ totalStudents }} 名学生</div></div><button class="btn btn-primary" @click="classModal=true">+ 新建班级</button></div>
    <div class="classes-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">班级列表</span></div>
        <div class="card-body" style="padding:10px">
          <div v-for="c in teacherStore.classes" :key="c.id" class="cls" :class="{active:current?.id===c.id}" @click="current=c">
            <div class="row" style="justify-content:space-between"><b>{{ c.name }}</b><span class="tag tag-blue">{{ c.students.length }} 人</span></div>
            <div class="small muted">{{ c.desc }} · {{ fmtDate(c.createdAt) }}</div>
          </div>
        </div>
      </div>
      <div class="card" style="min-width:0" v-if="current">
        <div class="card-head">
          <span class="card-title">{{ current.name }} · 学生列表</span>
          <div class="row"><input v-model="kw" class="input" style="width:180px" placeholder="搜索学生" /><button class="btn btn-sm" @click="studentModal=true">+ 添加学生</button><button class="btn btn-sm" @click="batchModal=true">批量添加</button><button class="btn btn-sm" @click="publish">同步资料到本班学生</button><button class="btn btn-sm" @click="importRecords">导入测试记录</button></div>
        </div>
        <div class="table-wrap"><table><thead><tr><th>姓名</th><th>邮箱</th><th>测试数</th><th>平均正确率</th><th>状态</th><th>操作</th></tr></thead><tbody>
          <tr v-for="s in filteredStudents" :key="s.id">
            <td><div class="cell-name">{{ s.name }}</div><div class="cell-sub">{{ s.email }}</div></td>
            <td>{{ s.email }}</td><td>{{ recordsOf(s.id).length }}</td>
            <td><span class="tag" :class="accuracyOf(s.id)>=80?'tag-green':'tag-orange'">{{ accuracyOf(s.id) }}%</span></td>
            <td><span class="tag tag-green">正常</span></td>
            <td><button class="op-icon op-danger" title="移除学生" @click="removeStudent(s.id)"><SvgIcon name="trash" :size="15" /></button></td>
          </tr>
        </tbody></table></div>
        <div v-if="!filteredStudents.length" class="empty">暂无学生</div>
      </div>
    </div>

    <div v-if="classModal" class="modal-mask" @click.self="classModal=false"><div class="modal"><div class="modal-head"><span>新建班级</span><span class="x" @click="classModal=false">×</span></div><div class="modal-body"><div class="field" style="margin-bottom:12px"><label>班级名称</label><input v-model="classForm.name" class="input" /></div><div class="field"><label>班级描述</label><input v-model="classForm.desc" class="input" /></div></div><div class="modal-foot"><button class="btn" @click="classModal=false">取消</button><button class="btn btn-primary" @click="saveClass">保存</button></div></div></div>
    <div v-if="studentModal" class="modal-mask" @click.self="studentModal=false"><div class="modal"><div class="modal-head"><span>添加学生</span><span class="x" @click="studentModal=false">×</span></div><div class="modal-body"><div class="form-grid"><div class="field"><label>姓名</label><input v-model="studentForm.name" class="input" placeholder="请输入注册姓名" /></div><div class="field"><label>邮箱</label><input v-model="studentForm.email" class="input" placeholder="请输入注册邮箱" /></div></div><button class="btn" style="margin-top:12px" @click="searchStudent">搜索已注册学生</button><div v-if="foundStudent" class="found-student"><div><b>{{ foundStudent.name }}</b><div class="small muted">{{ foundStudent.email }}</div></div><button class="btn btn-primary btn-sm" @click="attachFound">添加到当前班级</button></div><div v-else class="small muted" style="margin-top:12px">按姓名和邮箱精确匹配，只会显示一个已注册且未分班的学生。</div></div><div class="modal-foot"><button class="btn" @click="studentModal=false">取消</button></div></div></div>
    <div v-if="batchModal" class="modal-mask" @click.self="batchModal=false"><div class="modal"><div class="modal-head"><span>批量添加学生</span><span class="x" @click="batchModal=false">×</span></div><div class="modal-body"><div class="field"><label>每行一名已注册学生：姓名,邮箱</label><textarea v-model="batchText" class="textarea" style="min-height:140px" placeholder="李华,lihua@stu.edu.cn"></textarea></div></div><div class="modal-foot"><button class="btn" @click="batchModal=false">取消</button><button class="btn btn-primary" @click="saveBatch">导入</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
    <div v-if="err" class="toast" style="background:#b91c1c">{{ err }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore, fmtDate, type ClassInfo } from '@/stores/demoData'
import { eduApi } from '@/api'
import { connectBackend } from '@/api/bootstrap'

const current = ref<ClassInfo | null>(teacherStore.classes[0] ?? null)
const kw = ref(''); const tip = ref(''); const err = ref('')
const totalStudents = computed(() => teacherStore.classes.reduce((s, c) => s + c.students.length, 0))
const filteredStudents = computed(() => current.value?.students.filter((s) => !kw.value || s.name.includes(kw.value) || String(s.email || '').includes(kw.value)) ?? [])
const recordsOf = (sid: string) => teacherStore.records.filter((r) => r.studentId === sid)
const accuracyOf = (sid: string) => Math.round(recordsOf(sid).reduce((s, r) => s + r.accuracy, 0) / Math.max(1, recordsOf(sid).length))
const refresh = async (keepId?: string) => {
  const ok = await connectBackend()
  current.value = teacherStore.classes.find((c) => c.id === keepId) ?? teacherStore.classes[0] ?? null
  return ok
}
onMounted(() => { void refresh() })

const classModal = ref(false); const studentModal = ref(false); const batchModal = ref(false)
const classForm = reactive({ name: '', desc: '' })
const studentForm = reactive({ name: '', email: '' })
const foundStudent = ref<any>(null)
const batchText = ref('')
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const removeStudent = async (sid: string) => {
  err.value = ''
  try { await eduApi.deleteStudent(sid); await refresh(current.value?.id); toast('已删除学生') }
  catch (e: any) { err.value = e?.message || '删除学生失败' }
}
const saveClass = async () => {
  if (!classForm.name) return toast('请输入班级名称')
  err.value = ''
  try {
    const res: any = await eduApi.addClass({ name: classForm.name, desc: classForm.desc })
    await refresh(res?.id)
    classModal.value = false; classForm.name = ''; classForm.desc = ''; toast('班级已创建')
  } catch (e: any) { err.value = e?.message || '创建班级失败' }
}
const searchStudent = async () => {
  err.value = ''; foundStudent.value = null
  if (!studentForm.name || !studentForm.email) return toast('请输入姓名和邮箱')
  try {
    const res: any = await eduApi.lookupStudents(studentForm.name, studentForm.email)
    const list = Array.isArray(res) ? res : (res?.list || [])
    if (!list.length) return toast('未找到匹配的已注册学生')
    foundStudent.value = list[0]
  } catch (e: any) { err.value = e?.message || '搜索学生失败' }
}
const attachFound = async () => {
  if (!foundStudent.value || !current.value) return
  err.value = ''
  try {
    await eduApi.attachStudent({ classId: current.value.id, studentId: foundStudent.value.id })
    const ok = await refresh(current.value.id)
    if (!ok) throw new Error('学生已加入班级，但刷新列表失败，请重新进入页面')
    studentModal.value = false; foundStudent.value = null; toast('学生已加入班级')
  } catch (e: any) { err.value = e?.message || '添加学生失败' }
}
const saveBatch = async () => {
  if (!current.value) return
  const lines = batchText.value.split('\n').map((l) => l.trim()).filter(Boolean)
  const students = lines.map((l) => { const [name, email] = l.split(/[,，]/); return { name, email: email ?? '' } })
  err.value = ''
  try {
    await eduApi.batchAddStudents({ classId: current.value.id, students })
    const ok = await refresh(current.value.id)
    if (!ok) throw new Error('学生已写入后端，但刷新列表失败，请重新进入页面')
    batchModal.value = false; toast(`已导入 ${lines.length} 名学生，初始密码 123456`)
  } catch (e: any) { err.value = e?.message || '批量导入失败' }
}
const publish = async () => {
  err.value = ''
  try { await eduApi.syncStudents(current.value ? { classId: current.value.id } : {}); await refresh(current.value?.id); toast('已同步知识库与题库独立副本到本班学生') }
  catch (e: any) { err.value = e?.message || '同步失败' }
}
const importRecords = () => toast('测试记录由学生在线答题后自动写入，无需手动导入')
</script>

<style scoped>
.classes-layout { display: grid; grid-template-columns: 270px 1fr; gap: 16px; align-items: start; }
.cls { padding: 10px 12px; border-radius: 8px; cursor: pointer; }
.cls:hover { background: #f8fafc; } .cls.active { background: #f5f3ff; }
.found-student { margin-top:14px;padding:12px 14px;border:1px solid var(--line);border-radius:10px;display:flex;align-items:center;justify-content:space-between;gap:12px;background:#f8fafc; }
td a { color: var(--danger); }
.cell-name { font-weight: 600; color: var(--ink); }
.cell-sub { font-size: 12px; color: var(--ink-3); margin-top: 1px; }
.op-icon { width: 26px; height: 26px; display: inline-grid; place-items: center; border: 1px solid var(--line); border-radius: var(--r-sm); background: var(--gray-50); color: var(--ink-2); font-size: 13px; cursor: pointer; }
.op-icon:hover { border-color: var(--brand-500); color: var(--brand-600); }
.op-danger { color: var(--danger-600); background: var(--danger-50); border-color: transparent; }
.op-danger:hover { color: var(--danger-600); border-color: var(--danger-600); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: var(--r-sm); z-index: 200; }
@media (max-width: 900px) { .classes-layout { grid-template-columns: 1fr; } }
</style>

<style scoped src="@/styles/teacher/classes.css"></style>
