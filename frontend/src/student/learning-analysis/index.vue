<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html">知识库管理</a>
      <a href="graph.html">知识图谱</a>
      <a href="question-bank.html">题库管理</a>
      <a href="paper-gen.html">智能组卷</a>
      <a href="test-center.html">测试中心</a>
      <a href="learning-analysis.html" class="active">学情分析</a>
    </nav>
    <span class="spacer"></span>
  </header>
  
  <div class="wrap" id="wrap"></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_LearningAnalysis' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


