<template>
  <AdminShell title="用户管理">
    <div class="page-head"><div><div class="page-title">用户管理</div><div class="page-sub">维护三端账号、分类与状态</div></div><div class="row"><button class="btn" @click="toast('导入功能演示')">导入</button><button class="btn" @click="exportCsv">导出</button><button class="btn btn-primary" @click="openForm()">+ 新增用户</button></div></div>
    <div class="user-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">账号分类</span></div>
        <div class="card-body" style="padding:8px">
          <div v-for="c in cats" :key="c" class="list-item" :class="{active:cat===c}" @click="pickCat(c)">{{ c }} <span class="small muted">({{ countOf(c) }})</span></div>
        </div>
      </div>
      <div class="card" style="min-width:0">
        <div class="card-head"><div class="row"><input v-model="kw" class="input" style="width:220px" placeholder="搜索昵称 / 用户名 / 手机" /><button class="btn btn-primary btn-sm" @click="doFind">查询</button><button class="btn btn-sm" @click="kw='';cat='全部'">重置</button></div></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>昵称</th><th>用户名</th><th>分类</th><th>状态</th><th>性别</th><th>手机</th><th>邮箱</th><th>描述</th><th>创建时间</th><th style="width:150px">操作</th></tr></thead>
            <tbody>
              <tr v-for="u in paged" :key="u.id">
                <td><a @click="detail=u">{{ u.nickname }}</a></td><td>{{ u.username }}</td><td><span class="tag tag-purple">{{ u.category }}</span></td>
                <td><span class="tag" :class="u.status==='正常'?'tag-green':'tag-red'">{{ u.status }}</span></td>
                <td>{{ u.gender }}</td><td>{{ u.phone }}</td><td>{{ u.email }}</td><td>{{ u.description }}</td><td>{{ fmtDate(u.createTime) }}</td>
                <td><a @click="openForm(u)">修改</a><a @click="resetPwd(u)">重置密码</a><a class="danger" @click="remove(u)">删除</a></td>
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
            <div class="field"><label>昵称</label><input v-model="form.nickname" class="input" /></div>
            <div class="field"><label>用户名</label><input v-model="form.username" class="input" :disabled="!!form.id" /></div>
            <div class="field"><label>分类</label><select v-model="form.category" class="select"><option v-for="c in ['管理员','教师','学生','访客']" :key="c">{{ c }}</option></select></div>
            <div class="field"><label>性别</label><select v-model="form.gender" class="select"><option>男</option><option>女</option></select></div>
            <div class="field"><label>手机</label><input v-model="form.phone" class="input" /></div>
            <div class="field"><label>邮箱</label><input v-model="form.email" class="input" /></div>
            <div class="field"><label>状态</label><select v-model="form.status" class="select"><option>正常</option><option>停用</option></select></div>
            <div class="field"><label>角色</label><input v-model="form.rolesText" class="input" placeholder="多个角色用逗号分隔" /></div>
          </div>
          <div class="field" style="margin-top:12px"><label>描述</label><textarea v-model="form.description" class="textarea"></textarea></div>
        </div>
        <div class="modal-foot"><button class="btn" @click="form=null">取消</button><button class="btn btn-primary" @click="save">保存</button></div>
      </div>
    </div>
    <div v-if="detail" class="modal-mask" @click.self="detail=null">
      <div class="modal"><div class="modal-head"><span>用户详情</span><span class="x" @click="detail=null">×</span></div><div class="modal-body">
        <div v-for="r in detailRows" :key="r.k" class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line)"><span class="muted">{{ r.k }}</span><b>{{ r.v }}</b></div>
      </div><div class="modal-foot"><button class="btn" @click="detail=null">关闭</button></div></div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, uid, fmtDate, type User } from '@/stores/demoData'

const cats = ['全部', '管理员', '教师', '学生', '访客']
const cat = ref('全部'); const kw = ref(''); const applied = ref(''); const page = ref(1); const size = 6
const form = ref<any>(null); const detail = ref<User | null>(null); const tip = ref('')
const filtered = computed(() => adminStore.users.filter((u) => {
  const k = applied.value.trim().toLowerCase()
  return (cat.value === '全部' || u.category === cat.value) && (!k || u.nickname.toLowerCase().includes(k) || u.username.toLowerCase().includes(k) || u.phone.includes(k))
}))
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size)))
const paged = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
const countOf = (c: string) => c === '全部' ? adminStore.users.length : adminStore.users.filter((u) => u.category === c).length
const pickCat = (c: string) => { cat.value = c; page.value = 1 }
const doFind = () => { applied.value = kw.value; page.value = 1 }
const openForm = (u?: User) => { form.value = u ? reactive({ ...u, rolesText: u.roles.join(',') }) : reactive({ id: uid(), username: '', nickname: '', gender: '男', status: '正常', category: '学生', roles: [], rolesText: '学生', phone: '', email: '', description: '', createTime: Date.now() }) }
const save = () => {
  if (!form.value) return
  const data = { ...form.value, roles: String(form.value.rolesText).split(',').map((s: string) => s.trim()).filter(Boolean) }
  delete data.rolesText
  const i = adminStore.users.findIndex((u) => u.id === data.id)
  if (i >= 0) adminStore.users[i] = data; else adminStore.users.unshift(data)
  form.value = null; toast('保存成功')
}
const resetPwd = (u: User) => toast('已重置 ' + u.nickname + ' 的密码为 123456')
const remove = (u: User) => { adminStore.users.splice(adminStore.users.indexOf(u), 1); toast('已删除用户') }
const exportCsv = () => {
  const rows = filtered.value.map((u) => [u.nickname, u.username, u.category, u.status, u.phone, u.email].join(','))
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.join('\n')], { type: 'text/csv' })); a.download = '用户列表.csv'; a.click()
}
const detailRows = computed(() => {
  const u = detail.value
  return u ? [
    { k: '昵称', v: u.nickname }, { k: '用户名', v: u.username }, { k: '分类', v: u.category },
    { k: '状态', v: u.status }, { k: '性别', v: u.gender }, { k: '手机', v: u.phone },
    { k: '邮箱', v: u.email }, { k: '角色', v: u.roles.join(' / ') }, { k: '描述', v: u.description },
    { k: '创建时间', v: fmtDate(u.createTime) },
  ] : []
})
const toast = (msg: string) => { tip.value = msg; window.setTimeout(() => { tip.value = '' }, 2200) }
</script>

<style scoped>
.user-layout { display: grid; grid-template-columns: 210px 1fr; gap: 16px; align-items: start; }
td a { margin-right: 12px; }
.danger { color: var(--danger); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .user-layout { grid-template-columns: 1fr; } }
</style>
