<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html">知识库管理</a>
      <a href="graph.html">知识图谱</a>
      <a href="question-bank.html">题库管理</a>
      <a href="paper-gen.html">智能组卷</a>
      <a href="test-center.html" class="active">测试中心</a>
      <a href="learning-analysis.html">学情分析</a>
    </nav>
    <span class="spacer"></span>
  </header>
  
  <main class="main">
    <div class="page-head">
      <h1>测试中心</h1>
      <div class="sub">选择一套试卷开始测试，系统自动阅卷并记录答题正误与耗时，用于分析知识薄弱点。</div>
    </div>
  
    <div class="stat-cards" id="statCards"></div>
  
    <div class="section">
      <h2>选择试卷 <span class="badge">来自智能组卷保存的试卷</span></h2>
      <div class="paper-grid" id="paperGrid"></div>
    </div>
  
    <div class="section">
      <h2>测试记录 <span class="badge" id="recordBadge"></span></h2>
      <div class="table-card">
        <table class="doc-table">
          <thead><tr><th>试卷</th><th>得分</th><th>正确率</th><th>用时</th><th>测试时间</th><th>操作</th></tr></thead>
          <tbody id="recordBody"></tbody>
        </table>
      </div>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './stu-common.js?raw'

defineOptions({ name: 'ProtoStudent_TestCenter' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


