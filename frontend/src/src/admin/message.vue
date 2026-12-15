<template>
  <AdminShell title="消息中心">
    <div class="page-head"><div><div class="page-title">消息中心</div><div class="page-sub">站内消息与面向我的公告</div></div><span class="tag tag-red">{{ unread }} 条未读</span></div>

    <div class="card">
      <div class="card-head">
        <div class="tabs" style="margin:0;border:none">
          <span class="tab" :class="{active:tab==='msg'}" @click="tab='msg'">我的消息 ({{ adminStore.messages.length }})</span>
          <span class="tab" :class="{active:tab==='notice'}" @click="tab='notice'">我的公告 ({{ myNotices.length }})</span>
        </div>
        <button v-if="tab==='msg'" class="btn btn-sm" @click="readAll">全部已读</button>
      </div>
      <div class="table-wrap">
        <table v-if="tab==='msg'">
          <thead><tr><th>标题</th><th>类型</th><th>状态</th><th>时间</th><th style="width:160px">操作</th></tr></thead>
          <tbody>
            <tr v-for="m in adminStore.messages" :key="m.id">
              <td><a @click="viewing = m"><span v-if="m.status==='未读'" class="dot"></span>{{ m.title }}</a></td>
              <td><span class="tag" :class="m.type==='系统'?'tag-blue':'tag-purple'">{{ m.type }}</span></td>
              <td><span class="tag" :class="m.status==='未读'?'tag-orange':''">{{ m.status }}</span></td>
              <td>{{ fmtTime(m.ts) }}</td>
              <td><a v-if="m.status==='未读'" @click="read(m)">标记已读</a><a class="danger" @click="remove(m)">删除</a></td>
            </tr>
          </tbody>
        </table>
        <table v-else>
          <thead><tr><th>标题</th><th>分类</th><th>状态</th><th>发布人</th><th>时间</th></tr></thead>
          <tbody>
            <tr v-for="n in myNotices" :key="n.id">
              <td><a @click="viewNotice = n">{{ n.title }}</a></td><td><span class="tag tag-blue">{{ n.type }}</span></td>
              <td><span class="tag tag-green">{{ n.status }}</span></td><td>{{ n.createUserString }}</td><td>{{ fmtDate(n.publishTime) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="tab==='msg' && !adminStore.messages.length" class="empty">暂无消息</div>
    </div>

    <div v-if="viewing" class="modal-mask" @click.self="viewing=null">
      <div class="modal">
        <div class="modal-head"><span>{{ viewing.title }}</span><span class="x" @click="viewing=null">×</span></div>
        <div class="modal-body"><p>{{ viewing.content }}</p><div class="small muted" style="margin-top:16px">{{ fmtTime(viewing.ts) }}</div></div>
        <div class="modal-foot"><button class="btn" @click="viewing=null">关闭</button></div>
      </div>
    </div>
    <div v-if="viewNotice" class="modal-mask" @click.self="viewNotice=null">
      <div class="modal">
        <div class="modal-head"><span>{{ viewNotice.title }}</span><span class="x" @click="viewNotice=null">×</span></div>
        <div class="modal-body"><p>{{ viewNotice.content }}</p><div class="small muted" style="margin-top:16px">发布人：{{ viewNotice.createUserString }} · {{ fmtDate(viewNotice.publishTime) }}</div></div>
        <div class="modal-foot"><button class="btn" @click="viewNotice=null">关闭</button></div>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, fmtDate, fmtTime, type Message, type Notice } from '@/stores/demoData'

const tab = ref<'msg' | 'notice'>('msg')
const viewing = ref<Message | null>(null)
const viewNotice = ref<Notice | null>(null)
const myNotices = computed(() => adminStore.notices.filter((n) => n.status === '已发布'))
const unread = computed(() => adminStore.messages.filter((m) => m.status === '未读').length)
const read = (m: Message) => { m.status = '已读' }
const readAll = () => { adminStore.messages.forEach((m) => { m.status = '已读' }) }
const remove = (m: Message) => { adminStore.messages.splice(adminStore.messages.indexOf(m), 1) }
</script>

<style scoped>
.dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #dc2626; margin-right: 7px; }
.danger { color: var(--danger); margin-left: 12px; }
td a + a { margin-left: 12px; }
</style>
