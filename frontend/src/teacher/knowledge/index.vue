<template>
  <div id="topbar"></div>
  <main class="main">
    <div class="page-head">
      <div><h1>知识库管理</h1><div class="sub">按班级管理课程、章节、知识点三级分类下的教学大纲、课件、视频与考试要求。</div></div>
      <div class="acts">
        <select class="input" id="classSel" style="width:auto;min-width:200px"></select>
        <button class="btn" id="btnPublish">发布到学生端</button>
        <button class="btn btn-primary" id="btnUpload">+ 上传资料</button>
      </div>
    </div>
    <div class="layout">
      <div class="card" style="padding:14px">
        <div style="display:flex;align-items:center;justify-content:space-between;margin:2px 4px 10px">
          <span style="font-size:12px;color:var(--muted);font-weight:600">课程知识库</span>
          <button class="btn btn-sm" id="btnNewCat">+ 新增课程</button>
        </div>
        <div class="cat-list" id="catList"></div>
      </div>
      <div class="card">
        <div class="type-tabs" id="typeTabs"></div>
        <div id="matList"></div>
      </div>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoTeacher_Knowledge' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


