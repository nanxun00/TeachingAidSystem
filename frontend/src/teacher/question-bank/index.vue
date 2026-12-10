<template>
  <div id="topbar"></div>
  <main class="main">
    <div class="page-head">
      <div><h1>题库与试卷管理</h1><div class="sub">按班级维护题目与试卷，支持上传试卷、批量录入题目。</div></div>
      <div class="acts">
        <select class="input" id="classSel" style="width:auto;min-width:200px"></select>
        <button class="btn" id="btnPublish">发布到学生端</button>
        <button class="btn" id="btnAddQ">+ 添加题目</button>
        <button class="btn btn-primary" id="btnUploadP">+ 上传试卷</button>
      </div>
    </div>
  
    <div class="card">
      <div class="tabs" id="tabs"><button data-t="q" class="active">题目库</button><button data-t="p">试卷库</button></div>
      <div id="content"></div>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoTeacher_QuestionBank' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


