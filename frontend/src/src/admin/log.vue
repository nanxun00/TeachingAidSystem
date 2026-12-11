<template>
  <AdminShell title="系统日志">
    <div class="page-head"><div><div class="page-title">系统日志</div><div class="page-sub">登录日志与操作日志全程留痕</div></div><button class="btn" @click="exportCsv">导出 CSV</button></div>

    <div class="card">
      <div class="card-head">
        <div class="tabs" style="margin:0;border:none">
          <span class="tab" :class="{active:tab==='login'}" @click="tab='login'">登录日志</span>
          <span class="tab" :class="{active:tab==='op'}" @click="tab='op'">操作日志</span>
        </div>
        <div class="row">
          <input v-model="kw" class="input" style="width:200px" placeholder="搜索用户 / 内容" />
          <button class="btn btn-sm" @click="kw=''">重置</button>
        </div>
      </div>
      <div class="table-wrap">
        <table v-if="tab === 'login'">
          <thead><tr><th>时间</th><th>用户</th><th>行为</th><th>状态</th><th>IP</th><th>地点</th><th>浏览器</th><th>系统</th></tr></thead>
          <tbody>
            <tr v-for="l in filteredLogin" :key="l.id">
              <td><a @click="detail = l">{{ fmtTime(l.ts) }}</a></td><td>{{ l.user }}</td><td>{{ l.action }}</td>
              <td><span class="tag" :class="l.status==='成功'?'tag-green':'tag-red'">{{ l.status }}</span></td>
              <td>{{ l.ip }}</td><td>{{ l.place }}</td><td>{{ l.browser }}</td><td>{{ l.os }}</td>
            </tr>
          </tbody>
        </table>
        <table v-else>
          <thead><tr><th>时间</th><th>操作人</th><th>内容</th><th>模块</th><th>状态</th><th>IP</th><th>耗时</th><th>浏览器</th></tr></thead>
          <tbody>
            <tr v-for="l in filteredOp" :key="l.id">
              <td><a @click="detail = l">{{ fmtTime(l.ts) }}</a></td><td>{{ l.user }}</td><td>{{ l.content }}</td><td>{{ l.module }}</td>
              <td><span class="tag" :class="l.status==='成功'?'tag-green':'tag-red'">{{ l.status }}</span></td>
              <td>{{ l.ip }}</td><td>{{ l.cost }} ms</td><td>{{ l.browser }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="!filtered.length" class="empty">暂无匹配日志</div>
    </div>

    <div v-if="detail" class="modal-mask" @click.self="detail = null">
      <div class="modal">
        <div class="modal-head"><span>日志详情</span><span class="x" @click="detail = null">×</span></div>
        <div class="modal-body">
          <div v-for="r in detailRows" :key="r.k" class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--line)"><span class="muted">{{ r.k }}</span><b>{{ r.v }}</b></div>
        </div>
        <div class="modal-foot"><button class="btn" @click="detail = null">关闭</button></div>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, fmtTime, type LogItem } from '@/stores/demoData'

const tab = ref<'login' | 'op'>('login')
const kw = ref('')
const detail = ref<LogItem | null>(null)
const filteredLogin = computed(() => adminStore.loginLogs.filter((l) => match(l)))
const filteredOp = computed(() => adminStore.opLogs.filter((l) => match(l)))
const filtered = computed(() => tab.value === 'login' ? filteredLogin.value : filteredOp.value)
const match = (l: LogItem) => {
  const k = kw.value.trim().toLowerCase()
  return !k || l.user.toLowerCase().includes(k) || (l.content ?? l.action).toLowerCase().includes(k)
}
const detailRows = computed(() => {
  const l = detail.value
  if (!l) return []
  return [
    { k: '时间', v: fmtTime(l.ts) }, { k: '用户', v: l.user }, { k: '行为', v: l.action },
    { k: '状态', v: l.status }, { k: 'IP 地址', v: l.ip }, { k: '地点', v: l.place },
    { k: '浏览器', v: l.browser }, { k: '操作系统', v: l.os },
    { k: '模块', v: l.module ?? '—' }, { k: '内容', v: l.content ?? '—' },
  ]
})
const exportCsv = () => {
  const rows = filtered.value.map((l) => [fmtTime(l.ts), l.user, l.action, l.status, l.ip, l.place, l.browser, l.os].join(','))
  const blob = new Blob(['\ufeff' + rows.join('\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob); a.download = '系统日志.csv'; a.click(); URL.revokeObjectURL(a.href)
}
</script>
