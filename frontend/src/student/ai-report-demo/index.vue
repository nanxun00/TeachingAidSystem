<template>
  <div class="topbar">
    <span class="logo">教学辅助系统</span><span class="sep"></span><span class="c">学情分析 / AI 报告</span>
    <span class="spacer"></span>
    <button class="tb-btn" onclick="window.print()">打印</button>
    <button class="tb-btn blue">重新生成</button>
  </div>
  
  <div class="sheet">
    <div class="cover">
      <div class="in">
        <div class="eyebrow">AI LEARNING ANALYTICS · 2026 FALL</div>
        <h1>AI 学情分析报告</h1>
        <div class="who">
          <span>分析对象 <b>2023 级计算机 1 班 · 张建国</b></span>
          <span>数据范围 <b>近 8 次测试 / 96 道客观题</b></span>
          <span>生成时间 <b>2026-11-18 09:42</b></span>
        </div>
      </div>
      <div class="no">REPORT NO.<b>AR-20261118-01</b></div>
    </div>
  
    <div class="hero">
      <div class="bigscore">
        <div class="ring">
          <svg viewBox="0 0 150 150">
            <circle cx="75" cy="75" r="61" fill="none" stroke="#eef1f5" stroke-width="11"/>
            <circle cx="75" cy="75" r="61" fill="none" stroke="#2563eb" stroke-width="11" stroke-linecap="round" stroke-dasharray="299 84"/>
          </svg>
          <div class="n"><b>78</b><span>综合学情指数</span></div>
        </div>
        <div class="grade">整体评级 <b>良好</b></div>
      </div>
      <div class="metrics">
        <div class="metric"><div class="k">平均正确率</div><div class="v">78.4<small>%</small></div><div class="d up">↑ 较上次 +6.2%</div></div>
        <div class="metric"><div class="k">累计测试</div><div class="v">8<small> 次</small></div><div class="d">共 96 道客观题</div></div>
        <div class="metric"><div class="k">平均单题用时</div><div class="v">42<small> 秒</small></div><div class="d bad">高于建议值 8 秒</div></div>
        <div class="metric"><div class="k">薄弱知识点</div><div class="v">3<small> 个</small></div><div class="d">建议优先复习</div></div>
      </div>
    </div>
  
    <div class="body">
      <div class="block">
        <div class="bh"><span class="idx">01</span><h2>AI 综合诊断</h2><span class="note">基于全量答题数据的分析结论</span></div>
        <div class="ai-quote">
          <p>综合近 8 次测试数据，该生整体呈<b>稳步上升</b>趋势，平均正确率 78.4%，较初期提升 12 个百分点。知识结构方面，<b>栈与队列</b>、<b>线性表</b>掌握扎实（正确率 ≥ 85%），但在<b>图</b>、<b>树与二叉树</b>两个知识点上正确率偏低（分别为 54%、62%），且单题用时明显偏长，说明基础概念尚未完全内化。题型上，<b>多选题</b>是主要失分点（正确率 51%），反映对概念边界的辨识不够清晰。</p>
          <div class="tags">
            <span class="g">上升趋势 +12%</span><span class="r">图 54%</span><span class="r">树与二叉树 62%</span>
            <span class="y">多选题 51%</span><span>用时偏高 8 秒</span>
          </div>
        </div>
      </div>
  
      <div class="block">
        <div class="bh"><span class="idx">02</span><h2>能力画像与趋势</h2><span class="note">四维能力与正确率变化</span></div>
        <div class="charts">
          <div class="chart">
            <h3>四维能力画像</h3><div class="note">正确率 / 稳定性 / 时间效率 / 题型均衡</div>
            <div class="radar-row">
              <svg viewBox="0 0 218 210">
                <g transform="translate(109,102)">
                  <polygon points="0,-80 80,0 0,80 -80,0" fill="none" stroke="#edf0f4"/>
                  <polygon points="0,-53 53,0 0,53 -53,0" fill="none" stroke="#f0f2f6"/>
                  <polygon points="0,-27 27,0 0,27 -27,0" fill="none" stroke="#f0f2f6"/>
                  <line x1="0" y1="-80" x2="0" y2="80" stroke="#f0f2f6"/><line x1="-80" y1="0" x2="80" y2="0" stroke="#f0f2f6"/>
                  <polygon points="0,-62 66,0 0,50 -56,0" fill="rgba(37,99,235,.14)" stroke="#2563eb" stroke-width="2"/>
                  <g fill="#2563eb"><circle cx="0" cy="-62" r="3.4"/><circle cx="66" cy="0" r="3.4"/><circle cx="0" cy="50" r="3.4"/><circle cx="-56" cy="0" r="3.4"/></g>
                  <g font-size="10" fill="#98a1af" text-anchor="middle"><text x="0" y="-92">掌握 78</text><text x="0" y="100">效率 62</text></g>
                  <text x="102" y="4" font-size="10" fill="#98a1af" text-anchor="end">准确 82</text>
                  <text x="-102" y="4" font-size="10" fill="#98a1af">均衡 70</text>
                </g>
              </svg>
              <div class="rl">
                <div class="i"><div class="a"><span>掌握度</span><b>78</b></div><div class="bar"><i style="width:78%"></i></div></div>
                <div class="i"><div class="a"><span>准确度</span><b>82</b></div><div class="bar"><i style="width:82%"></i></div></div>
                <div class="i"><div class="a"><span>时间效率</span><b>62</b></div><div class="bar"><i style="width:62%;background:#d08a2e"></i></div></div>
                <div class="i"><div class="a"><span>题型均衡</span><b>70</b></div><div class="bar"><i style="width:70%"></i></div></div>
              </div>
            </div>
          </div>
          <div class="chart trend">
            <h3>正确率趋势</h3><div class="note">近 8 次测试 · 62% → 84%</div>
            <svg viewBox="0 0 470 200" preserveAspectRatio="none">
              <g stroke="#f0f2f6"><line x1="36" y1="24" x2="462" y2="24"/><line x1="36" y1="68" x2="462" y2="68"/><line x1="36" y1="112" x2="462" y2="112"/><line x1="36" y1="156" x2="462" y2="156"/></g>
              <g font-size="10" fill="#b1b9c6" text-anchor="end"><text x="30" y="28">90</text><text x="30" y="72">75</text><text x="30" y="116">60</text><text x="30" y="160">45</text></g>
              <path d="M52,106 L110,94 L168,100 L226,76 L284,64 L342,72 L400,44 L452,30" fill="none" stroke="#2563eb" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
              <g fill="#fff" stroke="#2563eb" stroke-width="2.2"><circle cx="52" cy="106" r="4"/><circle cx="110" cy="94" r="4"/><circle cx="168" cy="100" r="4"/><circle cx="226" cy="76" r="4"/><circle cx="284" cy="64" r="4"/><circle cx="342" cy="72" r="4"/><circle cx="400" cy="44" r="4"/><circle cx="452" cy="30" r="4"/></g>
              <g font-size="10.5" fill="#9aa3b1" text-anchor="middle"><text x="52" y="190">T1</text><text x="110" y="190">T2</text><text x="168" y="190">T3</text><text x="226" y="190">T4</text><text x="284" y="190">T5</text><text x="342" y="190">T6</text><text x="400" y="190">T7</text><text x="452" y="190">T8</text></g>
            </svg>
          </div>
        </div>
      </div>
  
      <div class="block">
        <div class="bh"><span class="idx">03</span><h2>知识点与题型</h2><span class="note">按正确率排序，低正确率优先复习</span></div>
        <div class="mastery">
          <div>
            <h4>知识点掌握度</h4>
            <div class="mrow"><span class="n">图</span><span class="t"><i style="width:54%;background:#d0524a"></i></span><span class="v">54%</span><span class="lv r">薄弱</span></div>
            <div class="mrow"><span class="n">树与二叉树</span><span class="t"><i style="width:62%;background:#d08a2e"></i></span><span class="v">62%</span><span class="lv y">一般</span></div>
            <div class="mrow"><span class="n">排序</span><span class="t"><i style="width:71%;background:#d08a2e"></i></span><span class="v">71%</span><span class="lv y">一般</span></div>
            <div class="mrow"><span class="n">查找</span><span class="t"><i style="width:80%;background:#0e9f8a"></i></span><span class="v">80%</span><span class="lv g">掌握</span></div>
            <div class="mrow"><span class="n">线性表</span><span class="t"><i style="width:86%;background:#0e9f8a"></i></span><span class="v">86%</span><span class="lv g">掌握</span></div>
            <div class="mrow"><span class="n">栈与队列</span><span class="t"><i style="width:91%;background:#0e9f8a"></i></span><span class="v">91%</span><span class="lv g">掌握</span></div>
          </div>
          <div>
            <h4>题型正确率</h4>
            <div class="mrow"><span class="n">多选题</span><span class="t"><i style="width:51%;background:#d0524a"></i></span><span class="v">51%</span><span class="lv r">薄弱</span></div>
            <div class="mrow"><span class="n">填空题</span><span class="t"><i style="width:73%;background:#d08a2e"></i></span><span class="v">73%</span><span class="lv y">一般</span></div>
            <div class="mrow"><span class="n">判断题</span><span class="t"><i style="width:82%;background:#0e9f8a"></i></span><span class="v">82%</span><span class="lv g">良好</span></div>
            <div class="mrow"><span class="n">单选题</span><span class="t"><i style="width:88%;background:#0e9f8a"></i></span><span class="v">88%</span><span class="lv g">良好</span></div>
            <div style="margin-top:16px;padding:13px 15px;background:#f7f9ff;border:1px solid #e6ecfb;border-radius:10px;font-size:12.5px;color:#667084;line-height:1.9">
              <b style="color:#22459e">诊断提示</b> · 多选题正确率显著低于其他题型，建议针对「概念边界辨析」类题目加强训练，注意区分易混淆选项。
            </div>
          </div>
        </div>
      </div>
  
      <div class="block">
        <div class="bh"><span class="idx">04</span><h2>个性化学习路径</h2><span class="note">AI 规划的三阶段复习任务</span></div>
        <div class="path">
          <div class="step r"><span class="tag">基础</span><div class="w">第 1 周</div><h4>补强「图」基础</h4><p>回看「图」的教学大纲与课件，重点复习最短路径与最小生成树的适用场景差异，完成对应章节练习。</p></div>
          <div class="step y"><span class="tag">进阶</span><div class="w">第 2 周</div><h4>攻克「树与二叉树」</h4><p>针对遍历顺序易错点，结合视频讲解重做典型题；整理前序 / 中序 / 后序对照笔记，强化递归思维。</p></div>
          <div class="step"><span class="tag">检测</span><div class="w">第 3 周</div><h4>多选题专项 + 复测</h4><p>在智能组卷中生成「图、树与二叉树 + 多选题」专项练习卷，完成后提交测试，对比正确率变化。</p></div>
        </div>
      </div>
  
      <div class="end">
        <div class="ai">AI</div>
        <p>综合结论：该生学习状态<b>稳中向好</b>，优势在于基础概念的识记与单选判断；当前瓶颈集中在<b>图</b>与<b>树</b>的理解应用，以及多选题的概念辨析。按上述三阶段路径复习，预计 3 周后综合正确率可提升至 <b>85% 左右</b>。</p>
      </div>
      <div class="foot">本报告由教学辅助系统 AI 学情分析引擎生成 · 数据来源于本机测试记录 · 仅供参考</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_AiReportDemo' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


