<template>
  <AdminShell title="用户管理">
    <div class="page-head"><div><div class="page-title">用户管理</div><div class="page-sub">维护三端账号、分类与状态</div></div><div class="row"><button class="btn" @click="importUsers">导入</button><button class="btn" @click="exportCsv">导出</button><button class="btn btn-primary" @click="openForm()">+ 新增用户</button></div></div>
    <div class="user-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">账号分类</span></div>
        <div class="card-body" style="padding:8px">
          <div v-for="c in cats" :key="c" class="list-item" :class="{active:cat===c}" @click="pickCat(c)">{{ c }} <span class="small muted">({{ countOf(c) }})</span></div>
        </div>
      </div>
      <div class="card" style="min-width:0">
        <div class="card-head"><div class="row"><input v-model="kw" class="input" style="width:220px" placeholder="搜索用户名 / 邮箱" /><button class="btn btn-primary btn-sm" @click="doFind">查询</button><button class="btn btn-sm" @click="kw='';cat='全部'">重置</button></div></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>用户名</th><th>分类</th><th>状态</th><th>性别</th><th>邮箱</th><th>创建时间</th><th style="width:150px">操作</th></tr></thead>
            <tbody>
              <tr v-for="u in paged" :key="u.id">
                <td><a @click="detail=u">{{ u.username }}</a></td><td><span class="tag tag-purple">{{ u.category }}</span></td>
                <td><span class="tag" :class="u.status==='正常'?'tag-green':'tag-red'">{{ u.status }}</span></td>
                <td>{{ u.gender }}</td><td>{{ u.email }}</td><td>{{ fmtDate(u.createTime) }}</td>
                <td><div class="op-cell">
                  <button class="op-icon" title="修改" @click="openForm(u)"><SvgIcon name="edit" :size="15" /></button>
                  <button class="op-icon" title="重置密码" @click="resetPwd(u)"><SvgIcon name="refresh" :size="15" /></button>
                  <button class="op-icon op-danger" title="删除" @click="remove(u)"><SvgIcon name="trash" :size="15" /></button>
                </div></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="!filtered.length" class="empty">没有匹配的用户</div>
        <div class="pager" style="padding:0 18px 16px">
          <button class="btn btn-sm" :disabled="page<=1" @click="page--">上一页</button><span class="small">{{ page }} / {{ totalPages }}</span><button class="btn btn-sm" :disabled="page>=totalPages" @click="page++">下一页</button>
        </div>
      </div>
    </div>

    <div v-if="form" class="modal-mask" @click.self="form=null">
      <div class="modal">
        <div class="modal-head"><span>{{ form.id ? '修改用户' : '新增用户' }}</span><span class="x" @click="form=null">×</span></div>
        <div class="modal-body">
          <div class="form-grid">
            <div class="field"><label>用户名</label><input v-model="form.username" class="input" :disabled="!!form.id" /></div>
            <div class="field"><label>分类</label><select v-model="form.category" class="select"><option v-for="c in ['管理员','教师','学生']" :key="c">{{ c }}</option></select></div>
            <div class="field"><label>性别</label><select v-model="form.gender" class="select"><option>男</option><option>女</option></select></div>
            <div class="field"><label>邮箱</label><input v-model="form.email" class="input" /></div>
            <div class="field"><label>状态</label><select v-model="form.status" class="select"><option>正常</option><option>停用</option></select></div>
            <div class="field"><label>角色</label><input v-model="form.rolesText" class="input" placeholder="多个角色用逗号分隔" /></div>
          </div>
        </div>
        <div class="modal-foot"><button class="btn" @click="form=null">取消</button><button class="btn btn-primary" @click="save">保存</button></div>
      </div>
    </div>
    <div v-if="detail" class="modal-mask" @click.self="detail=null">
      <div class="modal"><div class="modal-head"><span>用户详情</span><span class="x" @click="detail=null">×</span></div><div class="modal-body">
        <div v-for="r in detailRows" :key="r.k" class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line)"><span class="muted">{{ r.k }}</span><b>{{ r.v }}</b></div>
      </div><div class="modal-foot"><button class="btn" @click="detail=null">关闭</button></div></div>
    </div>
    <div v-if="err" class="toast" style="background:#b91c1c">{{ err }}</div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, uid, fmtDate, type User } from '@/stores/demoData'
import { systemApi, encryptPassword } from '@/api'
import { connectAdmin } from '@/api/adminBootstrap'

const cats = ['全部', '管理员', '教师', '学生']
const cat = ref('全部'); const kw = ref(''); const applied = ref(''); const page = ref(1); const size = 6
const form = ref<any>(null); const detail = ref<User | null>(null); const tip = ref(''); const err = ref('')
const depts = ref<any[]>([])
const categoryMap: Record<string, string> = {}
const filtered = computed(() => adminStore.users.filter((u) => {
  const k = applied.value.trim().toLowerCase()
  return (cat.value === '全部' || u.category === cat.value) && (!k || u.username.toLowerCase().includes(k) || String(u.email || '').toLowerCase().includes(k))
}))
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size)))
const paged = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
const countOf = (c: string) => c === '全部' ? adminStore.users.length : adminStore.users.filter((u) => u.category === c).length
const pickCat = (c: string) => { cat.value = c; page.value = 1 }
const doFind = () => { applied.value = kw.value; page.value = 1 }
const listOf = (r: any): any[] => Array.isArray(r) ? r : (Array.isArray(r?.list) ? r.list : (Array.isArray(r?.records) ? r.records : []))
const refresh = async () => {
  adminStore.users.forEach((u: any) => { if (u.category) categoryMap[u.id] = u.category })
  await connectAdmin()
  adminStore.users.forEach((u: any) => { u.category = u.category || categoryMap[u.id] || '' })
}
onMounted(async () => {
  try { depts.value = listOf(await systemApi.listDepts({})) } catch { depts.value = [] }
})
const openForm = (u?: User) => { form.value = u ? reactive({ ...u, rolesText: u.roles.join(',') }) : reactive({ id: '', username: '', gender: '男', status: '正常', category: '学生', roles: [], rolesText: '学生', email: '', password: '123456' }) }
const roleIdsFor = (category: string): number[] => {
  if (category === '管理员') return [1]
  if (category === '教师') return [10]
  return [11]
}
const save = async () => {
  if (!form.value) return
  err.value = ''
  try {
    const f = form.value
    const body: any = {
      username: f.username, nickname: f.username,
      gender: f.gender === '女' ? 2 : 1,
      status: f.status === '停用' ? 0 : 1,
      email: f.email || undefined,
      deptId: depts.value[0]?.id ?? 1,
      roleIds: roleIdsFor(f.category),
    }
    if (f.id) {
      await systemApi.updateUser(f.id, body)
    } else {
      body.password = encryptPassword(f.password || '123456')
      await systemApi.addUser(body)
    }
    if (f.id) categoryMap[f.id] = f.category
    form.value = null; await refresh(); toast('保存成功')
  } catch (e: any) { err.value = e?.message || '保存失败' }
}
const resetPwd = async (u: User) => {
  err.value = ''
  try { await systemApi.resetUserPassword(u.id); toast('已重置 ' + u.username + ' 的密码为 123456') }
  catch (e: any) { err.value = e?.message || '重置失败' }
}
const remove = async (u: User) => {
  err.value = ''
  try { await systemApi.deleteUser([u.id]); delete categoryMap[u.id]; await refresh(); toast('已删除用户') }
  catch (e: any) { err.value = e?.message || '删除失败' }
}
const importUsers = () => toast('批量导入请使用系统管理端 Excel 导入功能')
const exportCsv = () => {
  const rows = filtered.value.map((u) => [u.username, u.category, u.status, u.gender, u.email].join(','))
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.join('\n')], { type: 'text/csv' })); a.download = '用户列表.csv'; a.click()
}
const detailRows = computed(() => {
  const u = detail.value
  return u ? [
    { k: '用户名', v: u.username }, { k: '分类', v: u.category },
    { k: '状态', v: u.status }, { k: '性别', v: u.gender },
    { k: '邮箱', v: u.email }, { k: '角色', v: u.roles.join(' / ') },
    { k: '创建时间', v: fmtDate(u.createTime) },
  ] : []
})
const toast = (msg: string) => { tip.value = msg; window.setTimeout(() => { tip.value = '' }, 2200) }
</script>

<style scoped>
.user-layout { display: grid; grid-template-columns: 210px 1fr; gap: 16px; align-items: start; }
td a { margin-right: 12px; }
.danger { color: var(--danger); }
.op-cell { display: flex; gap: 6px; }
.op-icon { width: 26px; height: 26px; display: inline-grid; place-items: center; border: 1px solid var(--line); border-radius: var(--r-sm); background: var(--gray-50); color: var(--ink-2); font-size: 13px; cursor: pointer; }
.op-icon:hover { border-color: var(--brand-500); color: var(--brand-600); }
.op-danger { color: var(--danger-600); background: var(--danger-50); border-color: transparent; }
.op-danger:hover { border-color: var(--danger-600); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: var(--r-sm); z-index: 200; }
@media (max-width: 900px) { .user-layout { grid-template-columns: 1fr; } }
</style>
