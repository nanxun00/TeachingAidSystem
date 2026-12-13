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
          <span class="tile-ico">{{ t.icon }}</span>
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
                <input v-else :type="f.type === 'number' ? 'number' : 'text'" v-model="form[f.key] as string & number" class="input" :disabled="!edit" />
              </div>
            </div>
          </div>
          <div v-if="!edit" class="small muted">点击右上角"修改配置"后可编辑，保存后立即生效。</div>
        </div>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore } from '@/stores/demoData'

interface Field { key: string; label: string; type: 'text' | 'number' | 'bool' }
const tabs = [
  { key: 'site', name: '网站配置', icon: '🌐', desc: '站点信息与版权', groups: [
    { title: '基础信息', fields: [
      { key: 'siteName', label: '网站名称', type: 'text' }, { key: 'siteDesc', label: '网站描述', type: 'text' },
      { key: 'copyright', label: '版权信息', type: 'text' }, { key: 'icp', label: 'ICP 备案号', type: 'text' },
    ] as Field[] },
  ] },
  { key: 'safe', name: '安全配置', icon: '🔒', desc: '密码策略与验证码', groups: [
    { title: '密码策略', fields: [
      { key: 'passwordErrorLockThreshold', label: '错误锁定阈值（次）', type: 'number' },
      { key: 'passwordErrorLockTime', label: '锁定时长（分钟）', type: 'number' },
      { key: 'captchaEnabled', label: '启用验证码', type: 'bool' },
    ] as Field[] },
  ] },
  { key: 'login', name: '登录配置', icon: '🔑', desc: '登录方式与会话', groups: [
    { title: '登录策略', fields: [
      { key: 'passwordErrorLockThreshold', label: '最大重试次数', type: 'number' },
      { key: 'captchaEnabled', label: '登录需验证码', type: 'bool' },
    ] as Field[] },
  ] },
  { key: 'mail', name: '邮件配置', icon: '✉', desc: 'SMTP 邮件服务', groups: [
    { title: 'SMTP 服务', fields: [
      { key: 'mailProtocol', label: '协议', type: 'text' }, { key: 'mailHost', label: '服务器地址', type: 'text' },
      { key: 'mailPort', label: '端口', type: 'number' }, { key: 'mailFrom', label: '发件人', type: 'text' },
    ] as Field[] },
  ] },
  { key: 'sms', name: '短信配置', icon: '📱', desc: '短信服务商与签名', groups: [
    { title: '短信服务', fields: [
      { key: 'smsSupplier', label: '服务商', type: 'text' }, { key: 'smsAccessKey', label: 'AccessKey', type: 'text' },
      { key: 'smsSignName', label: '短信签名', type: 'text' },
    ] as Field[] },
  ] },
  { key: 'storage', name: '存储配置', icon: '💾', desc: '文件上传与存储', groups: [
    { title: '存储策略', fields: [
      { key: 'storageType', label: '存储方式', type: 'text' }, { key: 'storagePath', label: '存储路径', type: 'text' },
      { key: 'maxFileSize', label: '单文件上限（MB）', type: 'number' },
    ] as Field[] },
  ] },
  { key: 'client', name: '客户端配置', icon: '📥', desc: '客户端版本与更新', groups: [
    { title: '客户端', fields: [
      { key: 'clientVersion', label: '当前版本', type: 'text' }, { key: 'clientAutoUpdate', label: '自动更新', type: 'bool' },
    ] as Field[] },
  ] },
]
const defaults: Record<string, string | number | boolean> = { ...adminStore.config }
const form = reactive<Record<string, string | number | boolean>>({ ...adminStore.config })
const active = ref('site')
const edit = ref(false)
const current = computed(() => tabs.find((t) => t.key === active.value) ?? tabs[0])
const save = () => { Object.assign(adminStore.config, form); edit.value = false }
const reset = () => { Object.assign(form, adminStore.config); edit.value = false }
const restore = () => { Object.assign(form, defaults); Object.assign(adminStore.config, defaults); edit.value = false }
</script>

<style scoped>
.cfg-layout { display: flex; gap: 16px; align-items: flex-start; }
.cfg-layout > .card:first-child { width: 190px; flex: none; padding: 8px; }
.tile { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; }
.tile:hover { background: #f8fafc; }
.tile.active { background: #eff6ff; color: var(--primary); font-weight: 600; }
.tile-ico { font-size: 15px; }
@media (max-width: 760px) { .cfg-layout { flex-direction: column; } .cfg-layout > .card:first-child { width: 100%; } }
</style>
