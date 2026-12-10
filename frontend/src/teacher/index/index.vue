<template>
  <div id="topbar"></div>
  <main class="main">
    <div class="page-head">
      <div><h1>教师工作台</h1><div class="sub">班级、资料与学情一站式管理。数据保存在本机浏览器。</div></div>
    </div>
  
    <div class="section-title"><span class="bar"></span>快速入口</div>
    <div class="quick">
      <a class="qcard" href="classes.html"><div class="ic">班</div><b>班级学生</b><span>自定义班级与学生名单</span></a>
      <a class="qcard" href="knowledge.html"><div class="ic">库</div><b>知识库管理</b><span>上传课件与教学资料</span></a>
      <a class="qcard" href="question-bank.html"><div class="ic">题</div><b>题库试卷</b><span>维护题目与上传试卷</span></a>
    </div>
  
    <div id="noticeArea"></div>
    <div id="classesArea"></div>
    <div id="recentArea"></div>
  </main>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoTeacher_Index' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


