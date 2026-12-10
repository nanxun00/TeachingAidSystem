<template>
  <div id="topbar"></div>
  <main class="main">
    <div class="page-head">
      <div><h1>班级与学生管理</h1><div class="sub">自定义班级、维护班级内学生，学生数据将用于学情分析与任务发布。</div></div>
      <div class="acts">
        <button class="btn btn-primary" id="btnNewClass">+ 新建班级</button>
      </div>
    </div>
  
    <div class="layout">
      <div class="card" style="padding:14px">
        <div style="font-size:12px;color:var(--muted);font-weight:600;margin:2px 4px 10px">班级列表</div>
        <div class="cls-list" id="clsList"></div>
      </div>
      <div class="card detail" id="detail"></div>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoTeacher_Classes' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


