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
  
  <main class="main" id="main" hidden>
    <div class="page-head">
      <div><h1>测试结果</h1><div class="sub" id="subTitle">—</div></div>
      <div style="display:flex;gap:9px;flex-wrap:wrap">
        <a class="btn btn-primary" href="learning-analysis.html">查看学情分析</a>
        <a class="btn btn-ghost" href="test-center.html">返回测试中心</a>
      </div>
    </div>
  
    <div class="score-hero">
      <div class="score-ring" id="ring"><div class="c"><b id="scoreNum">0</b><span>得分</span></div></div>
      <div class="hero-stats">
        <div class="hs"><div class="l">总分</div><div class="v" id="totalNum">—</div></div>
        <div class="hs"><div class="l">正确率</div><div class="v" id="accNum">—</div></div>
        <div class="hs"><div class="l">答对题数</div><div class="v ok" id="rightNum">—</div></div>
        <div class="hs"><div class="l">总耗时</div><div class="v warn" id="timeNum">—</div></div>
      </div>
    </div>
  
    <div class="section" id="weakSection" hidden>
      <h2>本次薄弱知识点</h2>
      <div class="weak-box"><h4>以下知识点建议优先复习</h4><div id="weakList"></div></div>
    </div>
  
    <div class="section">
      <h2>逐题结果 <span class="badge">绿=正确 · 红=错误 · 黄=未答或主观题</span></h2>
      <div id="qList"></div>
    </div>
  </main>
  
  <div class="main" id="notFound" hidden><div class="empty">未找到该测试记录。<br><br><a href="test-center.html">返回测试中心 →</a></div></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './stu-common.js?raw'

defineOptions({ name: 'ProtoStudent_TestResult' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


