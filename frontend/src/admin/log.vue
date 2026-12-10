<template>
  <AdminShell title="系统日志">
    <div class="page-head"><div><div class="page-title">系统日志</div><div class="page-sub">登录日志与操作日志各保留最新 20 条，每 5 秒自动刷新</div></div><div class="row"><button class="btn" @click="reload">刷新</button><button class="btn" @click="exportCsv">导出 CSV</button></div></div>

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
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, fmtTime, type LogItem } from '@/stores/demoData'
import { systemApi } from '@/api'

const tab = ref<'login' | 'op'>('login')
const kw = ref('')
const err = ref('')
const detail = ref<LogItem | null>(null)
const reload = async () => {
  err.value = ''
  try {
    const [loginRes, opRes] = await Promise.all([
      systemApi.listLogs({ size: 20, sort: 'createTime,desc', module: '登录' }),
      systemApi.listLogs({ size: 100, sort: 'createTime,desc' }),
    ])
    const listOf = (res: any): any[] => Array.isArray(res) ? res : (res?.list || res?.records || [])
    const map = (l: any): LogItem => ({
      id: String(l.id), user: l.createUserString || String(l.createUser || ''), action: l.description || '',
      status: Number(l.status) === 1 ? '成功' : '失败', ip: l.ip || '', place: l.address || '',
      browser: l.browser || '', os: l.os || '', module: l.module || '', content: l.description || '',
      cost: l.timeTaken ?? 0, ts: new Date(l.createTime || Date.now()).getTime(),
    }) as LogItem
    adminStore.loginLogs = listOf(loginRes).map(map).sort((a, b) => b.ts - a.ts).slice(0, 20)
    adminStore.opLogs = listOf(opRes).map(map)
      .filter((l) => !String(l.module || '').includes('登录'))
      .sort((a, b) => b.ts - a.ts).slice(0, 20)
  } catch (e: any) { err.value = e?.message || '加载日志失败' }
}
let timer = 0
onMounted(() => { void reload(); timer = window.setInterval(() => { void reload() }, 5000) })
onUnmounted(() => { if (timer) window.clearInterval(timer) })
watch(tab, () => { void reload() })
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
const exportCsv = async () => {
  err.value = ''
  try {
    const blob = await systemApi.exportLogs(tab.value === 'login' ? 'login' : 'operation', {})
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob); a.download = `${tab.value === 'login' ? '登录' : '操作'}日志.xlsx`; a.click(); URL.revokeObjectURL(a.href)
  } catch (e: any) { err.value = e?.message || '导出失败' }
}
</script>
