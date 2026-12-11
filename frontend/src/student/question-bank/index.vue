<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html">知识库管理</a>
      <a href="graph.html">知识图谱</a>
      <a href="question-bank.html" class="active">题库管理</a>
      <a href="paper-gen.html">智能组卷</a>
      <a href="test-center.html">测试中心</a>
      <a href="learning-analysis.html">学情分析</a>
    </nav>
    <span class="spacer"></span>
  </header>
  
  <div class="kb-layout">
    <aside class="kb-side">
      <div class="side-head"><span>试卷列表</span><button id="sideUpload">+ 上传</button></div>
      <nav class="cat-nav" id="paperNav"></nav>
      <div class="side-summary" id="sideSummary"></div>
    </aside>
  
    <main class="kb-main">
      <div class="kb-toolbar">
        <div class="crumb">题库管理 / <b id="crumbPaper">全部题目</b></div>
        <div class="tools">
          <input class="input search" id="kw" placeholder="搜索题干 / 答案">
          <select class="input" id="fType"><option value="">全部题型</option><option value="single">单选题</option><option value="multi">多选题</option><option value="blank">填空题</option><option value="judge">判断题</option></select>
          <select class="input" id="fDiff"><option value="">全部难度</option><option value="easy">简单</option><option value="medium">中等</option><option value="hard">困难</option></select>
          <button class="btn btn-ghost" id="btnAdd">添加题目</button>
          <button class="btn btn-primary" id="btnUpload">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4m0 0L8 8m4-4 4 4"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>
            上传试卷
          </button>
        </div>
      </div>
  
      <div class="stat-cards" id="statCards"></div>
  
      <div class="section">
        <h2>试卷列表 <span class="badge" id="paperBadge">—</span></h2>
        <div class="table-card">
          <table class="doc-table">
            <thead><tr><th>试卷名称</th><th>科目 / 知识点</th><th>题目数</th><th>上传日期</th><th>操作</th></tr></thead>
            <tbody id="paperBody"></tbody>
          </table>
        </div>
      </div>
  
      <div class="section">
        <h2>题目列表 <span class="badge" id="qBadge">—</span></h2>
        <div class="table-card">
          <table class="doc-table">
            <thead><tr><th style="width:52%">题干</th><th>题型</th><th>知识点</th><th>难度</th><th>分值</th><th>操作</th></tr></thead>
            <tbody id="qBody"></tbody>
          </table>
        </div>
      </div>
    </main>
  </div>
  
  <!-- 上传试卷 -->
  <div class="modal" id="upMask">
    <div class="box wide">
      <h3>上传试卷</h3>
      <p class="sub">上传试卷文件，或直接粘贴试卷文本，系统自动解析出每一道题并存入题库。</p>
      <div class="grid2">
        <div><label>试卷名称</label><input class="input" id="upName" placeholder="如：数据结构期中考试试卷"></div>
        <div><label>科目</label><input class="input" id="upSubject" placeholder="如：数据结构" value="数据结构"></div>
      </div>
      <label>选择试卷文件</label>
      <input class="input" type="file" id="upFile" accept=".txt,.md,.pdf,.png,.jpg,.jpeg,.bmp,.webp">
  
      <div class="ai-box">
        <div class="ai-head">
          <div><div class="ai-title">AI 读取题目 <span class="ai-soon">待接入</span></div>
            <div class="ai-sub">上传图片或 PDF 试卷，AI 自动逐题识别题干、选项与答案，并校验是否漏题。</div></div>
          <button type="button" class="btn btn-primary btn-sm" id="btnAiRead">AI 读取题目</button>
        </div>
        <div class="ai-body" id="aiBody">
          <div class="ai-placeholder">尚未选择图片 / PDF 文件。选择文件后点击「AI 读取题目」。</div>
        </div>
        <div class="ai-check" id="aiCheck" hidden>
          <div class="ai-check-h">完整性校验</div>
          <div class="ai-check-row"><span>识别题号</span><b id="ckNums">—</b></div>
          <div class="ai-check-row"><span>缺失题号</span><b id="ckMissing">—</b></div>
          <div class="ai-check-row"><span>缺答案 / 缺题干</span><b id="ckBad">—</b></div>
          <div class="ai-check-note">识别结果需人工确认后才会入库，避免读取不全。</div>
        </div>
      </div>
  
      <label>或粘贴试卷内容</label>
      <textarea class="paste" id="upText" placeholder="1. 下列关于栈的说法正确的是（  ）&#10;A. 先进先出&#10;B. 先进后出&#10;C. 随机进出&#10;D. 以上都不对&#10;答案：B&#10;解析：栈是限制在表的一端进行插入和删除的线性表。&#10;&#10;2. 队列的操作原则是____。&#10;答案：先进先出"></textarea>
      <div style="margin-top:8px"><button class="btn btn-ghost btn-sm" id="btnSample">填入示例试卷</button> <button class="btn btn-ghost btn-sm" id="btnParse">解析预览</button></div>
      <div class="format-tip" id="formatTip" hidden></div>
      <div class="row"><button class="btn btn-ghost" id="upCancel">取消</button><button class="btn btn-primary" id="upConfirm">保存试卷与题目</button></div>
    </div>
  </div>
  
  <!-- 添加题目 -->
  <div class="modal" id="qMask">
    <div class="box">
      <h3>添加题目</h3>
      <p class="sub">手动录入一道题，归入当前试卷。</p>
      <div class="grid2">
        <div><label>题型</label><select class="input" id="qType"><option value="single">单选题</option><option value="multi">多选题</option><option value="blank">填空题</option><option value="judge">判断题</option></select></div>
        <div><label>难度</label><select class="input" id="qDiff"><option value="easy">简单</option><option value="medium" selected>中等</option><option value="hard">困难</option></select></div>
        <div><label>知识点</label><input class="input" id="qPoint" placeholder="如：栈与队列"></div>
        <div><label>分值</label><input class="input" id="qScore" type="number" value="5" min="1"></div>
      </div>
      <label>题干</label><textarea class="input" id="qStem" style="height:76px;padding:10px;resize:vertical" placeholder="请输入题干"></textarea>
      <label>选项（每行一个，如 A. 选项内容；填空 / 判断可不填）</label><textarea class="input" id="qOpts" style="height:76px;padding:10px;resize:vertical" placeholder="A. 选项一&#10;B. 选项二"></textarea>
      <div class="grid2">
        <div><label>答案</label><input class="input" id="qAnswer" placeholder="如：B 或 先进先出"></div>
        <div><label>所属试卷</label><select class="input" id="qPaper"></select></div>
      </div>
      <label>解析（可选）</label><input class="input" id="qAnalysis" placeholder="答案解析">
      <div class="row"><button class="btn btn-ghost" id="qCancel">取消</button><button class="btn btn-primary" id="qConfirm">保存题目</button></div>
    </div>
  </div>
  
  <!-- 查看题目 -->
  <div class="modal" id="viewMask">
    <div class="box"><h3>题目详情</h3><div class="q-view" id="viewBody"></div>
      <div class="row"><button class="btn btn-ghost" id="viewCancel">关闭</button></div></div>
  </div>
  
  <div class="toast" id="toast"></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './stu-common.js?raw'

defineOptions({ name: 'ProtoStudent_QuestionBank' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


