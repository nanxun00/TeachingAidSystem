<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html">知识库管理</a>
      <a href="graph.html">知识图谱</a>
      <a href="question-bank.html">题库管理</a>
      <a href="paper-gen.html" class="active">智能组卷</a>
      <a href="test-center.html">测试中心</a>
      <a href="learning-analysis.html">学情分析</a>
    </nav>
    <span class="spacer"></span>
    <span class="top-tip">AI 按你的要求从题库中挑题组卷</span>
    <button class="icon-btn" id="toggleSide" title="隐藏 / 显示左侧栏">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></svg>
    </button>
  </header>
  
  <div class="workspace">
    <aside class="side">
      <div class="side-head"><span>我的试卷</span><button id="newBtn">+ 新建</button></div>
      <button class="new-compose" id="newCompose">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
        AI 组卷
      </button>
      <div class="side-label">已保存试卷</div>
      <div class="paper-list" id="paperList"></div>
      <div class="side-foot"><a href="question-bank.html">→ 前往题库管理</a></div>
    </aside>
  
    <section class="center">
      <div class="tabs">
        <button class="tab active" data-view="ai">AI 组卷</button>
        <button class="tab" data-view="search">检索组卷</button>
      </div>
  
      <!-- AI 组卷 -->
      <div class="view active" id="view-ai">
        <div class="chat" id="chat">
          <div class="empty" id="empty">
            <div class="mark"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M9 13h6M9 17h4"/></svg></div>
            <h1>说清楚要求，剩下的交给我</h1>
            <p>例如：出一套栈与队列的单元测试，5 道单选、2 道填空、2 道判断，难度中等。</p>
            <div class="cards" id="examples">
              <div class="card" data-q="出一套栈与队列的单元测试，5道单选、2道填空、2道判断，难度中等"><b>按知识点组卷</b><span>栈与队列 · 单选/填空/判断</span></div>
              <div class="card" data-q="出一套数据结构期中试卷，10道选择题、2道判断题，难度偏难"><b>期中模拟卷</b><span>综合知识点 · 偏难</span></div>
              <div class="card" data-q="生成一套以查找和排序为主的练习卷，8道题，难度简单"><b>专项练习</b><span>查找、排序 · 简单</span></div>
              <div class="card" data-q="随机出一套题，包含单选、多选、判断各2道，中等难度"><b>混合题型</b><span>随机知识点 · 中等</span></div>
            </div>
          </div>
          <div class="thread" id="thread" style="display:none"></div>
        </div>
        <div class="composer-wrap">
          <div class="composer">
            <textarea id="input" rows="1" placeholder="描述你的组卷要求，例如：出一套栈与队列的单元测验，5道单选…"></textarea>
            <button class="send" id="send" title="发送">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>
            </button>
          </div>
          <div class="composer-foot"><span>Enter 发送 · Shift + Enter 换行</span><span>题库共 <b id="qCount">0</b> 道题可选</span></div>
        </div>
      </div>
  
      <!-- 检索组卷 -->
      <div class="view" id="view-search">
        <div class="search-view">
          <div class="search-filters">
            <div class="search-bar">
              <input class="input search" id="sKw" placeholder="搜索题干 / 答案">
              <select class="input" id="sType"><option value="">全部题型</option><option value="single">单选题</option><option value="multi">多选题</option><option value="blank">填空题</option><option value="judge">判断题</option></select>
              <select class="input" id="sDiff"><option value="">全部难度</option><option value="easy">简单</option><option value="medium">中等</option><option value="hard">困难</option></select>
              <select class="input" id="sPoint"><option value="">全部知识点</option></select>
              <button class="btn btn-ghost" id="clearSel">清空已选</button>
            </div>
          </div>
          <div class="search-results">
            <div class="results-head"><span>题目列表 · 点击「加入试卷」选题</span><span id="resultCount">—</span></div>
            <div id="searchList"></div>
          </div>
        </div>
      </div>
    </section>
  
    <!-- 试卷预览 -->
    <aside class="preview">
      <div class="pv-head">
        <h3>当前试卷</h3>
        <div class="meta" id="pvMeta">尚未组卷</div>
        <input class="title-input" id="paperTitle" placeholder="试卷名称" value="我的组卷">
      </div>
      <div class="pv-body" id="pvBody"><div class="pv-empty">AI 组卷或检索添加题目后<br>试卷内容显示在这里</div></div>
      <div class="pv-foot">
        <button class="btn btn-primary" id="savePaper">保存试卷</button>
        <button class="btn btn-ghost" id="exportPaper">导出打印</button>
        <button class="btn btn-ghost" id="clearPaper">清空</button>
      </div>
    </aside>
  </div>
  
  <div class="toast" id="toast"></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_PaperGen' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


<style src="./page.css"></style>
