<template>
  <AdminShell title="角色管理">
    <div class="page-head"><div><div class="page-title">角色管理</div><div class="page-sub">按端维护页面与操作级权限</div></div><button class="btn btn-primary" @click="addRole">+ 新增角色</button></div>
    <div class="role-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">角色列表</span></div>
        <div class="card-body" style="padding:8px">
          <div v-for="r in adminStore.roles" :key="r.id" class="list-item" :class="{active:selected===r.id}" @click="pickRole(r.id)">
            <div class="row" style="justify-content:space-between"><b>{{ r.name }}</b><span v-if="r.sys" class="tag tag-blue">内置</span></div>
            <div class="small muted">{{ r.code }} · {{ r.description }}</div>
          </div>
        </div>
      </div>
      <div class="card" style="min-width:0">
        <div class="card-head">
          <div class="tabs" style="margin:0;border:none"><span class="tab" :class="{active:tab===0}" @click="tab=0">功能权限</span><span class="tab" :class="{active:tab===1}" @click="tab=1">角色用户</span></div>
          <span class="small muted">{{ currentRole?.name }}</span>
        </div>
        <div class="card-body">
          <template v-if="tab===0">
            <div class="row" style="margin-bottom:12px"><span class="small muted">数据范围：</span>
              <select v-model="currentScope" class="select" style="width:150px"><option :value="1">全部数据</option><option :value="2">本班数据</option><option :value="5">仅本人数据</option></select>
              <span class="spacer"></span><button class="btn btn-primary btn-sm" @click="savePerms">保存权限</button>
            </div>
            <div v-for="scope in permTree" :key="scope.title" class="perm-box">
              <h4>{{ scope.title }}</h4>
              <div v-for="page in scope.pages" :key="page.code" class="perm-page">
                <div class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px dashed var(--line)">
                  <b>{{ page.name }}</b>
                  <label class="small"><input type="checkbox" :checked="allChecked(page)" @change="togglePage(page, ($event.target as HTMLInputElement).checked)" /> 全选</label>
                </div>
                <div class="chips" style="padding:10px 0">
                  <label v-for="op in page.ops" :key="op" class="perm-op"><input type="checkbox" :checked="checked(page.code + ':' + op)" @change="toggle(page.code + ':' + op, ($event.target as HTMLInputElement).checked)" /> {{ op }}</label>
                </div>
              </div>
            </div>
          </template>
          <template v-else>
            <div class="row" style="margin-bottom:12px"><input v-model="userKw" class="input" style="max-width:240px" placeholder="搜索用户" /><span class="spacer"></span><button class="btn btn-sm" @click="assign">分配用户</button></div>
            <table><thead><tr><th>昵称</th><th>用户名</th><th>分类</th><th>状态</th><th>操作</th></tr></thead><tbody>
              <tr v-for="u in roleUsers" :key="u.id"><td>{{ u.nickname }}</td><td>{{ u.username }}</td><td>{{ u.category }}</td><td><span class="tag tag-green">{{ u.status }}</span></td><td><a class="danger" @click="removeUser(u.id)">移除</a></td></tr>
            </tbody></table>
            <div v-if="!roleUsers.length" class="empty">该角色暂无用户</div>
          </template>
        </div>
      </div>
    </div>
    <div v-if="tip" class="toast">{{ tip }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, uid } from '@/stores/demoData'

const selected = ref('r1')
const tab = ref(0)
const userKw = ref('')
const tip = ref('')
const currentRole = computed(() => adminStore.roles.find((r) => r.id === selected.value))
const currentScope = ref(1)
const perms = ref<string[]>([])
const pickRole = (id: string) => { selected.value = id; perms.value = [...(currentRole.value?.perms ?? [])]; currentScope.value = currentRole.value?.dataScope ?? 1 }
pickRole('r1')

const permTree = [
  { title: '教师端', pages: [
    { code: 'teacher:index', name: '工作台', ops: ['查看'] },
    { code: 'teacher:classes', name: '班级学生', ops: ['查看', '新增', '编辑', '删除', '发布'] },
    { code: 'teacher:knowledge', name: '知识库', ops: ['查看', '上传', '删除'] },
    { code: 'teacher:question-bank', name: '题库试卷', ops: ['查看', '新增', '发布'] },
  ] },
  { title: '学生端', pages: [
    { code: 'student:knowledge', name: '知识库', ops: ['查看', '新增'] },
    { code: 'student:question-bank', name: '题库', ops: ['查看', '上传'] },
    { code: 'student:test', name: '测试中心', ops: ['查看', '答题'] },
  ] },
  { title: '管理后台', pages: [
    { code: 'admin:user', name: '用户管理', ops: ['查看', '新增', '编辑', '删除'] },
    { code: 'admin:role', name: '角色管理', ops: ['查看', '编辑'] },
    { code: 'admin:notice', name: '通知公告', ops: ['查看', '发布', '删除'] },
    { code: 'admin:config', name: '系统配置', ops: ['查看', '编辑'] },
  ] },
]
const checked = (code: string) => perms.value.includes(code) || code.endsWith(':查看') && perms.value.includes(code.split(':')[0] + ':*')
const toggle = (code: string, on: boolean) => {
  if (on) { if (!perms.value.includes(code)) perms.value.push(code) }
  else perms.value = perms.value.filter((p) => p !== code)
}
const allChecked = (page: { code: string; ops: string[] }) => page.ops.every((op) => checked(page.code + ':' + op))
const togglePage = (page: { code: string; ops: string[] }, on: boolean) => page.ops.forEach((op) => toggle(page.code + ':' + op, on))
const savePerms = () => { if (currentRole.value) { currentRole.value.perms = [...perms.value]; currentRole.value.dataScope = currentScope.value } toast('权限已保存') }
const roleUsers = computed(() => adminStore.users.filter((u) => u.roles.includes(currentRole.value?.name ?? '') && (!userKw.value || u.nickname.includes(userKw.value))))
const removeUser = (id: string) => { const u = adminStore.users.find((x) => x.id === id); if (u) u.roles = u.roles.filter((r) => r !== currentRole.value?.name); toast('已移除用户') }
const assign = () => { const u = adminStore.users.find((x) => !x.roles.includes(currentRole.value?.name ?? '')); if (u) { u.roles.push(currentRole.value!.name); toast('已分配 ' + u.nickname) } else toast('没有可分配的用户') }
const addRole = () => { adminStore.roles.push({ id: uid(), name: '新角色', code: 'role_' + uid().slice(0, 4), sort: adminStore.roles.length + 1, status: '正常', dataScope: 5, description: '自定义角色', sys: false, perms: [] }); toast('已新增角色') }
const toast = (msg: string) => { tip.value = msg; window.setTimeout(() => { tip.value = '' }, 2200) }
</script>

<style scoped>
.role-layout { display: grid; grid-template-columns: 260px 1fr; gap: 16px; align-items: start; }
.perm-box { border: 1px solid var(--line); border-radius: 10px; padding: 14px; margin-bottom: 12px; }
.perm-box h4 { margin-bottom: 6px; color: var(--ink); }
.perm-page { border-bottom: 1px solid var(--line); padding-bottom: 4px; }
.perm-page:last-child { border-bottom: none; }
.perm-op { font-size: 13px; margin-right: 16px; display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
.danger { color: var(--danger); }
.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%); background: #0f172a; color: #fff; padding: 10px 20px; border-radius: 8px; z-index: 200; }
@media (max-width: 900px) { .role-layout { grid-template-columns: 1fr; } }
</style>
