<template>
  <header class="topbar">
    <span class="wordmark">教学辅助系统</span>
    <span class="divider"></span>
    <span class="exam-label">在线测试 · 全屏作答</span>
    <span class="spacer"></span>
    <div class="timer"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><span id="timerText">00:00:00</span></div>
    <a class="exit-btn" href="test-center.html" onclick="return confirm('退出后本次作答将不会保存，确认退出？')">退出测试</a>
  </header>
  
  <div class="work" id="work" hidden>
    <aside class="side">
      <h3>答题卡</h3>
      <div class="hint">点击题号跳转，绿色为已作答</div>
      <div class="card-grid" id="cardGrid"></div>
      <div class="side-foot">
        <div class="lg"><span><i style="background:var(--ok)"></i>已答</span><span><i style="background:#fff;border:1px solid var(--line)"></i>未答</span><span><i style="background:var(--warn)"></i>标记</span></div>
        <button class="btn btn-primary" id="submitBtn" style="width:100%;justify-content:center">交卷</button>
      </div>
    </aside>
    <div class="main">
      <div class="paper-bar">
        <div><div class="pt" id="paperName">—</div><div class="pm" id="paperMeta">—</div></div>
        <button class="btn btn-ghost btn-sm" id="markBtn">标记本题</button>
      </div>
      <div class="qarea">
        <div class="qwrap" id="qwrap"></div>
        <div class="qnav">
          <button class="btn btn-ghost" id="prevBtn">上一题</button>
          <button class="btn btn-ghost" id="nextBtn">下一题</button>
        </div>
      </div>
    </div>
  </div>
  
  <div class="empty" id="empty" hidden>
    <h2>未找到试卷</h2>
    <div>请从测试中心选择一套试卷开始测试。</div>
    <div style="margin-top:18px"><a class="btn btn-primary" href="test-center.html">返回测试中心</a></div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_TestTake' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


