<template>
  <AdminShell title="通知公告">
    <div class="page-head"><div><div class="page-title">通知公告</div><div class="page-sub">发布后教师端与学生端首页均可见</div></div><button class="btn btn-primary" @click="openForm()">+ 新增公告</button></div>

    <div class="card" style="margin-bottom:14px">
      <div class="card-body row">
        <input v-model="kw" class="input" style="max-width:280px" placeholder="搜索公告标题" />
        <select v-model="typeFilter" class="select" style="max-width:140px"><option value="全部">全部分类</option><option>公告</option><option>通知</option></select>
        <select v-model="statusFilter" class="select" style="max-width:140px"><option value="全部">全部状态</option><option>已发布</option><option>待发布</option></select>
        <button class="btn btn-primary" @click="doFind">查询</button><button class="btn" @click="reset">重置</button>
      </div>
    </div>

    <div class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>标题</th><th>发布人</th><th>范围</th><th>方式</th><th>分类</th><th>状态</th><th>定时</th><th>发布时间</th><th style="width:170px">操作</th></tr></thead>
          <tbody>
            <tr v-for="n in paged" :key="n.id">
              <td><a @click="viewing = n">{{ n.title }}</a></td><td>{{ n.createUserString }}</td><td>{{ n.noticeScope }}</td>
              <td>{{ n.noticeMethods.join(' / ') }}</td><td><span class="tag tag-blue">{{ n.type }}</span></td>
              <td><span class="tag" :class="n.status==='已发布'?'tag-green':'tag-orange'">{{ n.status }}</span></td>
              <td>{{ n.isTiming }}</td><td>{{ fmtDate(n.publishTime) }}</td>
              <td>
                <a @click="detail = n">详情</a><a @click="openForm(n)">修改</a>
                <a @click="toggleMore(n.id)">更多 {{ moreId===n.id?'▴':'▾' }}</a>
                <span v-if="moreId===n.id" class="more"><a class="danger" @click="remove(n)">删除</a></span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="!filtered.length" class="empty">暂无公告</div>
      <div class="pager" style="padding:0 18px 16px">
        <button class="btn btn-sm" :disabled="page<=1" @click="page--">上一页</button>
        <span class="small">{{ page }} / {{ totalPages }}</span>
        <button class="btn btn-sm" :disabled="page>=totalPages" @click="page++">下一页</button>
      </div>
    </div>

    <div v-if="form" class="modal-mask" @click.self="form=null">
      <div class="modal">
        <div class="modal-head"><span>{{ form.id ? '修改公告' : '新增公告' }}</span><span class="x" @click="form=null">×</span></div>
        <div class="modal-body">
          <div class="field" style="margin-bottom:12px"><label>标题</label><input v-model="form.title" class="input" /></div>
          <div class="form-grid" style="margin-bottom:12px">
            <div class="field"><label>分类</label><select v-model="form.type" class="select"><option>公告</option><option>通知</option></select></div>
            <div class="field"><label>发布范围</label><select v-model="form.noticeScope" class="select"><option>全部</option></select></div>
            <div class="field"><label>状态</label><select v-model="form.status" class="select"><option>已发布</option><option>待发布</option></select></div>
            <div class="field"><label>定时发布</label><select v-model="form.isTiming" class="select"><option>否</option><option>是</option></select></div>
          </div>
          <div class="field"><label>通知方式</label><div class="chips"><span v-for="m in ['弹窗','邮件']" :key="m" class="chip" :class="{active:form.noticeMethods.includes(m)}" @click="toggleMethod(m)">{{ m }}</span></div></div>
          <div class="field" style="margin-top:12px"><label>正文</label><textarea v-model="form.content" class="textarea"></textarea></div>
        </div>
        <div class="modal-foot"><button class="btn" @click="form=null">取消</button><button class="btn btn-primary" @click="save">保存</button></div>
      </div>
    </div>

    <div v-if="detail" class="modal-mask" @click.self="detail=null">
      <div class="modal">
        <div class="modal-head"><span>公告详情</span><span class="x" @click="detail=null">×</span></div>
        <div class="modal-body">
          <div v-for="r in detailRows" :key="r.k" class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line)"><span class="muted">{{ r.k }}</span><b>{{ r.v }}</b></div>
        </div>
        <div class="modal-foot"><button class="btn" @click="detail=null">关闭</button></div>
      </div>
    </div>
    <div v-if="viewing" class="modal-mask" @click.self="viewing=null">
      <div class="modal"><div class="modal-head"><span>{{ viewing.title }}</span><span class="x" @click="viewing=null">×</span></div><div class="modal-body"><p>{{ viewing.content }}</p></div><div class="modal-foot"><button class="btn" @click="viewing=null">关闭</button></div></div>
    </div>
    <div v-if="err" class="toast" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, fmtDate, type Notice } from '@/stores/demoData'
import { systemApi } from '@/api'

const kw = ref(''); const typeFilter = ref('全部'); const statusFilter = ref('全部')
const applied = reactive({ kw: '', type: '全部', status: '全部' })
const page = ref(1); const size = 5
const moreId = ref(''); const err = ref('')
const form = ref<any>(null)
const detail = ref<Notice | null>(null)
const viewing = ref<Notice | null>(null)

const statusNum = (v: string) => v === '已发布' ? 3 : v === '待发布' ? 2 : 1
const scopeName = (v: any) => Number(v) === 2 ? '指定用户' : '全部'
const statusName = (v: any) => Number(v) === 3 ? '已发布' : Number(v) === 2 ? '待发布' : '草稿'
const typeNum = (v: string) => v === '通知' ? '2' : '1'
const typeName = (v: any) => String(v) === '2' ? '通知' : String(v) === '3' ? '资源更新' : '公告'
const methodName = (v: any) => Number(v) === 1 ? '站内信' : Number(v) === 2 ? '弹窗' : Number(v) === 3 ? '邮件' : String(v)
const methodNum = (v: string) => v === '站内信' ? 1 : v === '弹窗' ? 2 : v === '邮件' ? 3 : 2
const listOf = (r: any): any[] => Array.isArray(r) ? r : (r?.list || r?.records || [])
const refresh = async () => {
  try {
    const list = listOf(await systemApi.listSystemNotices({ size: 100 }))
    adminStore.notices = list.map((n: any) => ({
      id: String(n.id), title: n.title || '', type: typeName(n.type),
      createUserString: n.createUserString || n.create_user_string || '系统管理员',
      noticeScope: scopeName(n.noticeScope ?? n.notice_scope),
      noticeMethods: (() => {
        const v = n.noticeMethods ?? n.notice_methods
        const arr = Array.isArray(v) ? v : (typeof v === 'string' ? (() => { try { const a = JSON.parse(v); return Array.isArray(a) ? a : [v] } catch { return v.split(',').filter(Boolean) } })() : [])
        return arr.map(methodName)
      })(),
      status: statusName(n.status), isTiming: n.isTiming ? '是' : '否',
      publishTime: n.publishTime ? new Date(n.publishTime).getTime() : 0, content: n.content || '',
    })) as any
  } catch (e: any) { err.value = e?.message || '加载公告失败' }
}
onMounted(() => { void refresh() })

const filtered = computed(() => adminStore.notices.filter((n) =>
  (!applied.kw || n.title.includes(applied.kw)) &&
  (applied.type === '全部' || n.type === applied.type) &&
  (applied.status === '全部' || n.status === applied.status)))
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size)))
const paged = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
const doFind = () => { applied.kw = kw.value; applied.type = typeFilter.value; applied.status = statusFilter.value; page.value = 1 }
const reset = () => { kw.value = ''; typeFilter.value = '全部'; statusFilter.value = '全部'; doFind() }
const toggleMore = (id: string) => { moreId.value = moreId.value === id ? '' : id }
const remove = async (n: Notice) => {
  err.value = ''
  try { await systemApi.deleteSystemNotice([n.id]); moreId.value = ''; await refresh() }
  catch (e: any) { err.value = e?.message || '删除失败' }
}
const openForm = (n?: Notice) => {
  form.value = n ? reactive({ ...n }) : reactive({ id: '', title: '', type: '公告', createUserString: '系统管理员', noticeScope: '全部', noticeMethods: ['弹窗'], status: '已发布', isTiming: '否', publishTime: Date.now(), content: '' })
}
const toggleMethod = (m: string) => {
  if (!form.value) return
  const arr = form.value.noticeMethods
  const i = arr.indexOf(m)
  if (i >= 0) arr.splice(i, 1); else arr.push(m)
}
const save = async () => {
  if (!form.value) return
  err.value = ''
  const f = form.value
  const isTiming = f.isTiming === '是'
  const body: any = {
    title: f.title, type: typeNum(f.type), content: f.content,
    noticeScope: 1,
    noticeUsers: [],
    noticeMethods: (Array.isArray(f.noticeMethods) ? f.noticeMethods : []).map(methodNum),
    isTiming,
    publishTime: isTiming && f.publishTime ? new Date(Number(f.publishTime)).toISOString() : null,
    isTop: false,
    status: statusNum(f.status),
  }
  try {
    if (f.id) { await systemApi.updateSystemNotice(f.id, body) } else { await systemApi.addSystemNotice(body) }
    form.value = null; await refresh()
  } catch (e: any) { err.value = e?.message || '保存失败' }
}
const detailRows = computed(() => {
  const n = detail.value
  return n ? [
    { k: '标题', v: n.title }, { k: '分类', v: n.type }, { k: '发布人', v: n.createUserString },
    { k: '范围', v: n.noticeScope }, { k: '方式', v: n.noticeMethods.join(' / ') },
    { k: '状态', v: n.status }, { k: '定时', v: n.isTiming }, { k: '发布时间', v: fmtDate(n.publishTime) },
  ] : []
})
</script>

<style scoped>
td a { margin-right: 12px; }
.more { position: absolute; background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 8px 12px; box-shadow: var(--shadow); }
.danger { color: var(--danger); }
</style>
