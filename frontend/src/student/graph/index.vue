<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html">知识库管理</a>
      <a href="graph.html" class="active">知识图谱</a>
      <a href="question-bank.html">题库管理</a>
      <a href="paper-gen.html">智能组卷</a>
      <a href="test-center.html">测试中心</a>
      <a href="learning-analysis.html">学情分析</a>
    </nav>
    <span class="spacer"></span>
  </header>
  
  <main class="kb-main">
    <div class="kb-toolbar">
      <div class="crumb">课程知识库 / <b>知识图谱</b></div>
      <div class="tools">
        <select class="input" id="courseSel" style="width:190px"></select>
        <input class="input search" id="pointKw" placeholder="筛选知识点">
        <button class="btn btn-primary" id="btnGen">生成知识图谱</button>
      </div>
    </div>
  
    <div class="stat-cards" id="statCards"></div>
  
    <div class="section">
      <h2>课程知识图谱 <span class="badge" id="graphBadge">—</span></h2>
      <div class="graph-layout">
        <aside class="panel">
          <h3>章节 / 知识点</h3>
          <div class="point-list" id="pointList"></div>
          <div class="side-note">图谱按「课程 → 章节 → 知识点」展开：大节点为课程，中节点为章节，小节点为知识点。<br>点击节点可查看所属章节与关联资料。</div>
        </aside>
  
        <div class="graph-canvas">
          <svg id="graphSvg" viewBox="0 0 760 560" preserveAspectRatio="xMidYMid meet"></svg>
          <div class="graph-tip">实线 = 课程-章节-知识点层级 · 虚线 = 跨章节关联</div>
          <div class="graph-hint">拖拽平移 · 滚轮缩放 · 点击节点查看详情</div>
        </div>
  
        <aside class="panel">
          <h3>节点详情</h3>
          <div id="graphDetail"><div class="detail-empty">点击图谱中的节点<br>查看知识点详情</div></div>
        </aside>
      </div>
    </div>
  
    <div class="charts">
      <div class="panel">
        <h3>章节知识点分布</h3>
        <div class="topq" id="chapterBars"></div>
      </div>
      <div class="panel">
        <h3>资料类型分布</h3>
        <div class="topq" id="typeBars"></div>
      </div>
    </div>
  
    <div class="section">
      <h2>知识点明细 <span class="badge">与知识库「课程 / 章节 / 知识点」分类同步</span></h2>
      <div class="table-card">
        <table class="doc-table">
          <thead><tr><th>知识点</th><th>所属章节</th><th>关联资料</th><th>资料类型</th><th>操作</th></tr></thead>
          <tbody id="detailBody"></tbody>
        </table>
      </div>
    </div>
  </main>
  
  <div class="toast" id="toast" style="position:fixed;left:50%;bottom:28px;transform:translateX(-50%) translateY(20px);background:#1f2328;color:#fff;padding:10px 18px;border-radius:10px;font-size:13.5px;opacity:0;pointer-events:none;transition:.2s;z-index:60"></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_Graph' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


