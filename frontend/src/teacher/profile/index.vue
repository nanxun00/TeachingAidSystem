<template>
  <div id="topbar"></div>
  <main class="main">
    <div class="page-head">
      <div><h1>个人空间</h1><div class="sub">查看我的个人信息。</div></div>
    </div>
  
    <div class="card" style="margin-bottom:18px"><div class="card-bd profile-head">
      <div class="av" id="pAvatar">教</div>
      <div><h1 id="pName">教师</h1><div class="who" id="pAccount">账号：—</div></div>
    </div></div>
  
    <div class="card"><div class="card-hd"><h2>基本信息</h2></div><div class="card-bd"><div class="info-grid">
      <div class="row"><div class="l">姓名</div><div class="v" id="iName">—</div></div>
      <div class="row"><div class="l">登录账号</div><div class="v" id="iUser">—</div></div>
      <div class="row"><div class="l">身份</div><div class="v">教师</div></div>
      <div class="row"><div class="l">登录时间</div><div class="v" id="iLogin">—</div></div>
    </div></div></div>
  </main>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoTeacher_Profile' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


