<template>
  <AdminShell title="接口文档">
    <div class="page-head">
      <div><div class="page-title">接口文档</div><div class="page-sub">教学辅助系统后端接口文档（来源于 Java 服务）</div></div>
      <a class="btn" :href="docUrl" target="_blank">在新窗口打开 ↗</a>
    </div>
    <div class="card">
      <div class="card-head"><span class="card-title">教学辅助系统 API</span><span class="small muted">{{ docUrl }}</span></div>
      <div class="card-body" style="padding:0">
        <iframe :src="docUrl" style="width:100%;height:calc(100vh - 260px);border:0" title="后端接口文档"></iframe>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import AdminShell from '@/components/AdminShell.vue'

const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) || window.location.origin
const docUrl = `${apiBase.replace(/\/$/, '')}/doc.html`
</script>
