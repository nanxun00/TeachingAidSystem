<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <nav class="top-nav">
      <a href="knowledge.html">知识库管理</a><a href="graph.html">知识图谱</a><a href="question-bank.html">题库管理</a>
      <a href="paper-gen.html">智能组卷</a><a href="test-center.html">测试中心</a><a href="learning-analysis.html">学情分析</a>
    </nav>
    <span class="spacer"></span><a class="space-link" href="profile.html" style="padding:6px 13px;border-radius:999px;background:#eaf1ff;color:#2563eb;font-size:12.5px;font-weight:600;text-decoration:none">个人空间</a>
  </header>
  <div class="wrap">
    <div class="card"><div class="profile-head">
      <div class="av" id="av">学</div>
      <div><h1 id="nm">同学</h1><div class="sub" id="em">—</div></div>
    </div></div>
  
    <div class="card"><h2>基本信息</h2><div class="info-grid">
      <div class="row"><div class="l">姓名</div><div class="v" id="iName">—</div></div>
      <div class="row"><div class="l">邮箱</div><div class="v" id="iEmail">—</div></div>
      <div class="row"><div class="l">身份</div><div class="v">学生</div></div>
      <div class="row"><div class="l">登录时间</div><div class="v" id="iTs">—</div></div>
    </div></div>
  
    <div style="text-align:center"><button class="btn" id="btnOut">退出登录</button></div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './stu-common.js?raw'

defineOptions({ name: 'ProtoStudent_Profile' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


