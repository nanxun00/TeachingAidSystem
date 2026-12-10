<template>
  <AdminShell title="公告信息中心">
    <div class="page-head"><div><div class="page-title">公告信息中心</div><div class="page-sub">仅展示面向我的公告，数据与教师端、学生端同源</div></div></div>

    <div class="card">
      <div class="card-head"><span class="card-title">我的公告 ({{ notices.length }})</span></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>标题</th><th>分类</th><th>状态</th><th>发布人</th><th>时间</th></tr></thead>
          <tbody>
            <tr v-for="n in notices" :key="n.id">
              <td><a @click="viewNotice = n">{{ n.title }}</a></td>
              <td><span class="tag tag-blue">{{ n.type }}</span></td>
              <td><span class="tag tag-green">{{ n.status }}</span></td>
              <td>{{ n.createUserString }}</td>
              <td>{{ fmtDate(n.publishTime) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="!notices.length" class="empty">暂无公告</div>
    </div>

    <div v-if="viewNotice" class="modal-mask" @click.self="viewNotice=null">
      <div class="modal">
        <div class="modal-head"><span>{{ viewNotice.title }}</span><span class="x" @click="viewNotice=null">×</span></div>
        <div class="modal-body"><p>{{ viewNotice.content }}</p><div class="small muted" style="margin-top:16px">发布人：{{ viewNotice.createUserString }} · {{ fmtDate(viewNotice.publishTime) }}</div></div>
        <div class="modal-foot"><button class="btn" @click="viewNotice=null">关闭</button></div>
      </div>
    </div>
    <div v-if="err" class="toast" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { fmtDate, type Notice } from '@/stores/demoData'
import { systemApi } from '@/api'

const notices = ref<Notice[]>([])
const viewNotice = ref<Notice | null>(null)
const err = ref('')

const typeName = (v: any) => String(v) === '2' ? '通知' : String(v) === '3' ? '资源更新' : '公告'
const methodName = (v: any) => Number(v) === 1 ? '站内信' : Number(v) === 2 ? '弹窗' : Number(v) === 3 ? '邮件' : String(v)

const refresh = async () => {
  err.value = ''
  try {
    const res: any = await systemApi.listUserNotices({ size: 100 })
    const list = Array.isArray(res) ? res : (res?.list || res?.records || [])
    notices.value = list.map((n: any) => {
      const methods = Array.isArray(n.noticeMethods) ? n.noticeMethods : []
      return {
        id: String(n.id),
        title: n.title || '',
        type: typeName(n.type),
        createUserString: n.createUserString || '系统管理员',
        noticeScope: '全部',
        noticeMethods: methods.map(methodName),
        status: '已发布',
        isTiming: n.isTiming ? '是' : '否',
        publishTime: n.publishTime ? new Date(n.publishTime).getTime() : 0,
        content: n.content || '',
      } as Notice
    })
  } catch (e: any) { err.value = e?.message || '加载公告失败' }
}

onMounted(() => { void refresh() })
</script>
