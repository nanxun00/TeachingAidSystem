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
          <div class="row"><input v-model="kw" class="input" style="width:180px" placeholder="搜索学生" /><button class="btn btn-sm" @click="studentModal=true">+ 添加学生</button><button class="btn btn-sm" @click="batchModal=true">批量添加</button><button class="btn btn-sm" @click="publish">发布资料到学生端</button><button class="btn btn-sm" @click="importRecords">导入测试记录</button></div>
        </div>
        <div class="table-wrap"><table><thead><tr><th>姓名</th><th>学号</th><th>邮箱</th><th>测试数</th><th>平均正确率</th><th>状态</th><th>操作</th></tr></thead><tbody>
          <tr v-for="s in filteredStudents" :key="s.id"><td>{{ s.name }}</td><td>{{ s.no }}</td><td>{{ s.email }}</td><td>{{ recordsOf(s.id).length }}</td><td><span class="tag" :class="accuracyOf(s.id)>=80?'tag-green':'tag-orange'">{{ accuracyOf(s.id) }}%</span></td><td><span class="tag tag-green">正常</span></td><td><a class="danger" @click="removeStudent(s.id)">删除</a></td></tr>
        </tbody></table></div>
        <div v-if="!filteredStudents.length" class="empty">暂无学生</div>
      </div>
    </div>

    <div v-if="classModal" class="modal-mask" @click.self="classModal=false"><div class="modal"><div class="modal-head"><span>新建班级</span><span class="x" @click="classModal=false">×</span></div><div class="modal-body"><div class="field" style="margin-bottom:12px"><label>班级名称</label><input v-model="classForm.name" class="input" /></div><div class="field"><label>班级描述</label><input v-model="classForm.desc" class="input" /></div></div><div class="modal-foot"><button class="btn" @click="classModal=false">取消</button><button class="btn btn-primary" @click="saveClass">保存</button></div></div></div>
    <div v-if="studentModal" class="modal-mask" @click.self="studentModal=false"><div class="modal"><div class="modal-head"><span>添加学生</span><span class="x" @click="studentModal=false">×</span></div><div class="modal-body"><div class="form-grid"><div class="field"><label>姓名</label><input v-model="studentForm.name" class="input" /></div><div class="field"><label>学号</label><input v-model="studentForm.no" class="input" /></div></div><div class="field" style="margin-top:12px"><label>邮箱</label><input v-model="studentForm.email" class="input" /></div></div><div class="modal-foot"><button class="btn" @click="studentModal=false">取消</button><button class="btn btn-primary" @click="saveStudent">保存</button></div></div></div>
    <div v-if="batchModal" class="modal-mask" @click.self="batchModal=false"><div class="modal"><div class="modal-head"><span>批量添加学生</span><span class="x" @click="batchModal=false">×</span></div><div class="modal-body"><div class="field"><label>每行一名学生：姓名,学号,邮箱</label><textarea v-model="batchText" class="textarea" style="min-height:140px" placeholder="李华,2022001,lihua@stu.edu.cn"></textarea></div></div><div class="modal-foot"><button class="btn" @click="batchModal=false">取消</button><button class="btn btn-primary" @click="saveBatch">导入</button></div></div></div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </TeacherShell>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import TeacherShell from '@/components/TeacherShell.vue'
import { teacherStore, uid, fmtDate, type ClassInfo } from '@/stores/demoData'

const current = ref<ClassInfo | null>(teacherStore.classes[0])
const kw = ref('')
const totalStudents = computed(() => teacherStore.classes.reduce((s, c) => s + c.students.length, 0))
const filteredStudents = computed(() => current.value?.students.filter((s) => !kw.value || s.name.includes(kw.value) || s.no.includes(kw.value)) ?? [])
const recordsOf = (sid: string) => teacherStore.records.filter((r) => r.studentId === sid)
const accuracyOf = (sid: string) => Math.round(recordsOf(sid).reduce((s, r) => s + r.accuracy, 0) / Math.max(1, recordsOf(sid).length))
const removeStudent = (sid: string) => { if (current.value) current.value.students = current.value.students.filter((s) => s.id !== sid); toast('已删除学生') }

const classModal = ref(false); const studentModal = ref(false); const batchModal = ref(false)
const classForm = reactive({ name: '', desc: '' })
const studentForm = reactive({ name: '', no: '', email: '' })
const batchText = ref(''); const tip = ref('')
const toast = (m: string) => { tip.value = m; window.setTimeout(() => { tip.value = '' }, 2200) }
const saveClass = () => { if (!classForm.name) return toast('请输入班级名称'); const c = { id: uid(), name: classForm.name, desc: classForm.desc, createdAt: Date.now(), students: [] }; teacherStore.classes.push(c); current.value = c; classModal.value = false; toast('班级已创建') }
const saveStudent = () => { if (!studentForm.name) return toast('请输入姓名'); current.value?.students.push({ id: uid(), name: studentForm.name, no: studentForm.no, email: studentForm.email }); studentModal.value = false; toast('学生已添加') }
const saveBatch = () => { const lines = batchText.value.split('\n').map((l) => l.trim()).filter(Boolean); lines.forEach((l) => { const [name, no, email] = l.split(/[,，]/); current.value?.students.push({ id: uid(), name, no: no ?? '', email: email ?? '' }) }); batchModal.value = false; toast(`已导入 ${lines.length} 名学生`) }
const publish = () => toast('已将知识库与题库资料发布到学生端')
const importRecords = () => toast('已从学生端导入测试记录')
</script>

<style scoped>
.classes-layout { display: grid; grid-template-columns: 270px 1fr; gap: 16px; align-items: start; }
.cls { padding: 10px 12px; border-radius: 8px; cursor: pointer; }
.cls:hover { background: #f8fafc; } .cls.active { background: #eff6ff; }
td a { color: var(--danger); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .classes-layout { grid-template-columns: 1fr; } }
</style>
