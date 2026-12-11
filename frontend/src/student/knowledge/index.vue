<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html" class="active">知识库管理</a>
      <a href="graph.html">知识图谱</a>
      <a href="question-bank.html">题库管理</a>
      <a href="paper-gen.html">智能组卷</a>
      <a href="test-center.html">测试中心</a>
      <a href="learning-analysis.html">学情分析</a>
    </nav>
    <div class="kb-search">
      <svg class="search-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
      <input class="input" id="globalKw" placeholder="搜索知识点或资料名称">
    </div>
    <span class="spacer"></span>
  </header>
  
  <div class="kb-layout">
    <aside class="kb-side">
      <div class="side-head"><span>课程知识库</span><button id="sideNewCat">+ 新建课程</button></div>
      <nav class="cat-nav" id="catNav"></nav>
      <div class="side-summary" id="sideSummary"></div>
    </aside>
  
    <main class="kb-main">
      <div class="kb-toolbar">
        <div class="crumb">课程知识库 / <b id="crumbCat">—</b></div>
        <div class="tools">
          <input class="input search" id="docKw" placeholder="筛选资料">
          <button class="btn btn-primary" id="pickFileBtn">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4m0 0L8 8m4-4 4 4"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>
            上传资料
          </button>
          <button class="btn btn-ghost" id="newCatBtn">新建课程</button>
          <input type="file" id="fileInput" accept=".pdf,.ppt,.pptx,.doc,.docx,.mp4,.txt,.md" hidden>
        </div>
      </div>
  
      <div class="stat-cards" id="statCards"></div>
  
      <div class="section">
        <h2>资料列表 <span class="badge" id="listBadge"></span></h2>
        <div class="table-card">
          <table class="doc-table">
            <thead><tr><th>名称</th><th>类型</th><th>大小</th><th>上传时间</th><th>操作</th></tr></thead>
            <tbody id="docBody"></tbody>
          </table>
          <div class="pager"><span id="pageInfo"></span><div class="pages" id="pager"></div></div>
        </div>
      </div>
  
      <div class="section">
        <h2>资料卡片 <span class="badge">资料归属到具体知识点 · 视频可播放示例</span></h2>
        <div class="doc-grid" id="docGrid"></div>
      </div>
  
      <div class="add-panel">
        <h3 id="addPanelTitle">添加内容</h3>
        <div class="tabs" id="addTabs">
          <button class="tab active" data-panel="text">粘贴文本</button>
          <button class="tab" data-panel="file">上传文件</button>
          <button class="tab" data-panel="url">网页链接</button>
        </div>
        <div class="panel active" id="panel-text">
          <textarea class="paste" id="pasteText" placeholder="把教学大纲、课件要点或考试说明粘贴到这里，会作为一份资料归入当前知识点。"></textarea>
          <div class="row">
            <select class="input" id="pasteType"><option value="outline">教学大纲</option><option value="slides">课件</option><option value="video">视频</option><option value="exam">考试要求</option></select>
            <button class="btn btn-primary" id="addTextBtn">加入该知识点</button>
          </div>
        </div>
        <div class="panel" id="panel-file">
          <div class="drop" id="dropZone"><b>点击选择文件，或将文件拖到此处</b><div class="file-hint">支持 PDF / PPT / DOC / MP4 / TXT / MD，加入当前知识点</div></div>
          <input type="file" id="dropInput" hidden>
        </div>
        <div class="panel" id="panel-url">
          <div class="url-row">
            <input class="input" id="urlInput" placeholder="https:// 输入课程资料或视频链接">
            <select class="input" id="urlType" style="width:130px;flex:none"><option value="video">视频</option><option value="slides">课件</option><option value="outline">教学大纲</option><option value="exam">考试要求</option></select>
            <button class="btn btn-primary" id="addUrlBtn">链接入库</button>
          </div>
        </div>
      </div>
    </main>
  </div>
  
  <!-- 新建 / 重命名分类：课程 / 章节 / 知识点 -->
  <div class="modal" id="nameMask">
    <div class="box">
      <h3 id="nameTitle">新建课程</h3>
      <p class="sub" id="nameSub">课程是知识库的最高层级，例如「数据结构」</p>
      <label>名称</label>
      <input class="input" id="nameInput" placeholder="请输入名称">
      <div class="row"><button class="btn btn-ghost" id="nameCancel">取消</button><button class="btn btn-primary" id="nameConfirm">保存</button></div>
    </div>
  </div>
  
  <!-- 上传资料 -->
  <div class="modal" id="upMask">
    <div class="box">
      <h3>上传资料</h3>
      <p class="sub">资料将归档到课程下某个章节的具体知识点</p>
      <label>资料名称</label>
      <input class="input" id="upName" placeholder="留空则使用文件名">
      <label>资料类型</label>
      <select class="input" id="upType"><option value="outline">教学大纲</option><option value="slides">课件</option><option value="video">视频</option><option value="exam">考试要求</option></select>
      <label>所属知识点（课程 / 章节 / 知识点）</label>
      <select class="input" id="upCat"></select>
      <label>文件</label>
      <input class="input" type="file" id="upFile">
      <div class="row"><button class="btn btn-ghost" id="upCancel">取消</button><button class="btn btn-primary" id="upConfirm">确认上传</button></div>
    </div>
  </div>
  
  <!-- 视频播放弹窗 -->
  <div class="video-mask" id="videoMask">
    <div class="video-box">
      <div class="vb-head"><span id="vbTitle">视频资料</span><button id="vbClose">&times;</button></div>
      <video id="vbPlayer" controls playsinline poster=""><source src="" type="video/mp4">您的浏览器不支持在线播放。</video>
      <div class="vb-foot">示例教学视频 · 栈与队列专题讲解 · 可在知识库中替换为实际课程视频</div>
    </div>
  </div>
  
  <div class="toast" id="toast"></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_Knowledge' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


