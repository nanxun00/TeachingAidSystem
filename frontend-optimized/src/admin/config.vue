<template>
  <AdminShell title="系统配置">
    <div class="page-head">
      <div><div class="page-title">系统配置中心</div><div class="page-sub">统一维护网站、安全、登录、邮件等运行参数</div></div>
      <div class="row">
        <button v-if="!edit" class="btn btn-primary" @click="edit = true">修改配置</button>
        <template v-else>
          <button class="btn btn-primary" @click="save">保存配置</button>
          <button class="btn" @click="reset">取消</button>
        </template>
        <button class="btn" @click="restore">恢复默认</button>
      </div>
    </div>
    <div class="cfg-layout">
      <div class="card">
        <div v-for="t in tabs" :key="t.key" class="tile" :class="{ active: active === t.key }" @click="active = t.key">
          <span class="tile-ico"><SvgIcon :name="t.icon" :size="18" /></span>
          <span>{{ t.name }}</span>
        </div>
      </div>
      <div class="card" style="flex:1">
        <div class="card-head"><span class="card-title">{{ current.name }}</span><span class="small muted">{{ current.desc }}</span></div>
        <div class="card-body">
          <div v-for="g in current.groups" :key="g.title" style="margin-bottom:22px">
            <h4 style="margin-bottom:12px;color:var(--ink)">{{ g.title }}</h4>
            <div class="form-grid">
              <div v-for="f in g.fields" :key="f.key" class="field">
                <label>{{ f.label }}</label>
                <input v-if="f.type === 'bool'" type="checkbox" v-model="form[f.key] as boolean" :disabled="!edit" style="width:18px;height:18px" />
                <input v-else :type="f.type === 'number' ? 'number' : f.type === 'password' ? 'password' : 'text'" v-model="form[f.key] as string & number" class="input" :disabled="!edit || f.disabled" />
              </div>
            </div>
          </div>
          <div v-if="!edit" class="small muted">点击右上角"修改配置"后可编辑，保存后立即生效。</div>
        </div>
      </div>
    </div>
    <div v-if="err" style="position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#b91c1c;color:#fff;padding:10px 20px;border-radius:8px;z-index:200">{{ err }}</div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore } from '@/stores/demoData'
import { systemApi } from '@/api'

interface Field { key: string; label: string; type: 'text' | 'number' | 'bool' | 'password'; disabled?: boolean }
const tabs = [
  { key: 'site', name: '网站配置', icon: 'globe', desc: '站点信息与版权', groups: [
    { title: '基础信息', fields: [
      { key: 'siteName', label: '网站名称', type: 'text' }, { key: 'siteDesc', label: '网站描述', type: 'text' },
      { key: 'copyright', label: '版权信息', type: 'text' }, { key: 'icp', label: 'ICP 备案号', type: 'text' },
    ] as Field[] },
  ] },
  { key: 'safe', name: '安全配置', icon: 'shield', desc: '密码策略与验证码', groups: [
    { title: '密码策略', fields: [
      { key: 'passwordErrorLockThreshold', label: '错误锁定阈值（次）', type: 'number' },
      { key: 'passwordErrorLockTime', label: '锁定时长（分钟）', type: 'number' },
      { key: 'captchaEnabled', label: '启用验证码', type: 'bool' },
    ] as Field[] },
  ] },
  { key: 'login', name: '登录配置', icon: 'key', desc: '登录方式与会话', groups: [
    { title: '登录策略', fields: [
      { key: 'passwordErrorLockThreshold', label: '最大重试次数', type: 'number' },
      { key: 'captchaEnabled', label: '登录需验证码', type: 'bool' },
    ] as Field[] },
  ] },
  { key: 'mail', name: '邮件配置', icon: 'mail', desc: '用于发送注册邮箱验证码', groups: [
    { title: 'SMTP 服务', fields: [
      { key: 'mailProtocol', label: '协议', type: 'text' }, { key: 'mailHost', label: '服务器地址', type: 'text' },
      { key: 'mailPort', label: '端口', type: 'number' }, { key: 'mailFrom', label: '发件人邮箱', type: 'text' },
      { key: 'mailPassword', label: '授权码/密码', type: 'password' }, { key: 'mailSslEnabled', label: '启用 SSL', type: 'bool' },
      { key: 'mailSslPort', label: 'SSL 端口', type: 'number' },
    ] as Field[] },
  ] },
  { key: 'client', name: '客户端配置', icon: 'monitor', desc: '客户端会话与登录策略', groups: [
    { title: '客户端', fields: [
      { key: 'clientId', label: '客户端 ID', type: 'text', disabled: true }, { key: 'maxLoginCount', label: '最大登录数（-1 不限）', type: 'number' },
      { key: 'activeTimeout', label: '活跃超时（秒）', type: 'number' }, { key: 'timeout', label: '令牌有效期（秒）', type: 'number' },
    ] as Field[] },
  ] },
]
const defaults: Record<string, string | number | boolean> = {
  siteName: '教学辅助系统', siteDesc: '教学数据一体化平台', copyright: '© 2026 教学辅助系统', icp: '',
  passwordErrorLockThreshold: 5, passwordErrorLockTime: 30, captchaEnabled: true,
  mailProtocol: 'smtp', mailHost: '', mailPort: 465, mailFrom: '',
  mailPassword: '', mailSslEnabled: true, mailSslPort: 465,
  clientId: '', maxLoginCount: -1, activeTimeout: 1800, timeout: 86400,
}
const backendCode: Record<string, string> = {
  siteName: 'SITE_TITLE', siteDesc: 'SITE_DESCRIPTION', copyright: 'SITE_COPYRIGHT', icp: 'SITE_BEIAN',
  passwordErrorLockThreshold: 'PASSWORD_ERROR_LOCK_COUNT', passwordErrorLockTime: 'PASSWORD_ERROR_LOCK_MINUTES', captchaEnabled: 'LOGIN_CAPTCHA_ENABLED',
  mailProtocol: 'MAIL_PROTOCOL', mailHost: 'MAIL_HOST', mailPort: 'MAIL_PORT', mailFrom: 'MAIL_USERNAME',
  mailPassword: 'MAIL_PASSWORD', mailSslEnabled: 'MAIL_SSL_ENABLED', mailSslPort: 'MAIL_SSL_PORT',
}
const form = reactive<Record<string, string | number | boolean>>({ ...defaults, ...adminStore.config })
const active = ref('site')
const edit = ref(false)
const err = ref('')
const optionIds: Record<string, number> = {}
const initial: Record<string, string | number | boolean> = { ...form }
let clientRaw: any = null
const current = computed(() => tabs.find((t) => t.key === active.value) ?? tabs[0])
const listOf = (r: any): any[] => Array.isArray(r) ? r : (Array.isArray(r?.list) ? r.list : (Array.isArray(r?.records) ? r.records : []))
const asNumber = (v: any, fallback = 0) => { const n = Number(v); return Number.isFinite(n) ? n : fallback }
onMounted(async () => {
  try {
    const options = listOf(await systemApi.listOptions({ size: 100 }))
    options.forEach((o: any) => { if (o.id && o.code) optionIds[o.code] = Number(o.id) })
    Object.keys(backendCode).forEach((key) => {
      const code = backendCode[key]
      const opt = options.find((o: any) => o.code === code)
      if (!opt) return
      const v = opt.value
      form[key] = typeof defaults[key] === 'number' ? asNumber(v) : typeof defaults[key] === 'boolean' ? (v === 'true' || v === '1') : v
    })
    const clients = listOf(await systemApi.listClients())
    clientRaw = clients[0] || null
    if (clientRaw) {
      form.clientId = clientRaw.clientId || ''
      form.maxLoginCount = asNumber(clientRaw.maxLoginCount, -1)
      form.activeTimeout = asNumber(clientRaw.activeTimeout, 1800)
      form.timeout = asNumber(clientRaw.timeout, 86400)
    }
    Object.assign(initial, form)
    Object.assign(adminStore.config, form)
  } catch (e: any) { err.value = e?.message || '加载配置失败' }
})
const saveOptions = async () => {
  const body = Object.keys(backendCode).filter((key) => optionIds[backendCode[key]]).map((key) => {
    const v = form[key]
    return { id: optionIds[backendCode[key]], code: backendCode[key], value: typeof v === 'boolean' ? (v ? '1' : '0') : String(v) }
  })
  if (body.length) await systemApi.saveOption(body)
}
const saveClientConfig = async () => {
  if (!clientRaw) return
  const body = {
    ...clientRaw,
    activeTimeout: asNumber(form.activeTimeout, 1800), timeout: asNumber(form.timeout, 86400),
    maxLoginCount: asNumber(form.maxLoginCount, -1),
  }
  await systemApi.saveClient(clientRaw.id, body)
  clientRaw = { ...clientRaw, ...body }
}
const saveAll = async () => {
  await saveOptions()
  await saveClientConfig()
}
const save = async () => {
  err.value = ''
  try { await saveAll(); Object.assign(initial, form); Object.assign(adminStore.config, form); edit.value = false }
  catch (e: any) { err.value = e?.message || '保存配置失败' }
}
const reset = () => { Object.assign(form, initial); edit.value = false }
const restore = async () => {
  err.value = ''
  try { Object.assign(form, initial); await save() }
  catch (e: any) { err.value = e?.message || '恢复默认失败' }
}
</script>

<style scoped>
.cfg-layout { display: flex; gap: 16px; align-items: flex-start; }
.cfg-layout > .card:first-child { width: 190px; flex: none; padding: 8px; }
.tile { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; }
.tile:hover { background: #f8fafc; }
.tile.active { background: #f5f3ff; color: var(--primary); font-weight: 600; }
.tile-ico { display: inline-flex; align-items: center; justify-content: center; width: 18px; height: 18px; flex: none; color: var(--ink-3); }
.tile.active .tile-ico { color: var(--primary); }
@media (max-width: 760px) { .cfg-layout { flex-direction: column; } .cfg-layout > .card:first-child { width: 100%; } }
</style>
