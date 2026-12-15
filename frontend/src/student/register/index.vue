<template>
  <div class="auth-page">
    <svg class="bg-lines" viewBox="0 0 1600 900" preserveAspectRatio="none" fill="none" stroke="rgba(255,255,255,.16)" stroke-width="1.2">
        <!-- 左上区域线条 -->
        <g stroke="rgba(255,255,255,.10)" stroke-width="1">
          <path d="M0 60 H340 M0 120 H340 M0 180 H340 M0 240 H340"/>
          <path d="M60 0 V280 M120 0 V280 M180 0 V280 M240 0 V280 M300 0 V280"/>
        </g>
        <g stroke="rgba(255,255,255,.16)" stroke-width="1.2">
          <path d="M20 230 L90 160 L170 200 L250 120 L330 175"/>
          <path d="M20 230 L170 200 L330 175"/>
          <path d="M90 160 L250 120"/>
          <circle cx="20" cy="230" r="5"/><circle cx="90" cy="160" r="7"/><circle cx="170" cy="200" r="6"/>
          <circle cx="250" cy="120" r="8"/><circle cx="330" cy="175" r="5"/>
        </g>
        <g stroke="rgba(255,255,255,.12)" stroke-width="1.2">
          <path d="M280 45 a60 60 0 0 1 60 60"/>
          <path d="M20 70 a70 70 0 0 1 70 -70"/>
          <path d="M300 240 q30 -30 60 0"/>
        </g>
        <!-- 知识网络连线（贯穿整页） -->
        <g stroke="rgba(255,255,255,.14)">
          <line x1="430" y1="80" x2="560" y2="150"/><line x1="560" y1="150" x2="700" y2="90"/>
          <line x1="700" y1="90" x2="760" y2="240"/><line x1="430" y1="80" x2="760" y2="240"/>
          <line x1="560" y1="150" x2="880" y2="200"/><line x1="760" y1="240" x2="880" y2="200"/>
          <line x1="880" y1="200" x2="1000" y2="120"/><line x1="880" y1="200" x2="1120" y2="260"/>
          <line x1="1000" y1="120" x2="1240" y2="180"/><line x1="1120" y1="260" x2="1240" y2="180"/>
          <line x1="1240" y1="180" x2="1360" y2="320"/><line x1="1120" y1="260" x2="1360" y2="320"/>
          <line x1="760" y1="240" x2="620" y2="300"/><line x1="620" y1="300" x2="800" y2="440"/>
          <line x1="620" y1="300" x2="960" y2="380"/><line x1="880" y1="200" x2="960" y2="380"/>
          <line x1="960" y1="380" x2="1180" y2="440"/><line x1="1120" y1="260" x2="1180" y2="440"/>
          <line x1="1180" y1="440" x2="1400" y2="500"/><line x1="1360" y1="320" x2="1400" y2="500"/>
          <line x1="800" y1="440" x2="1050" y2="520"/><line x1="960" y1="380" x2="1050" y2="520"/>
          <line x1="560" y1="150" x2="620" y2="300"/>
        </g>
        <g fill="rgba(147,197,253,.10)" stroke="rgba(255,255,255,.30)">
          <circle cx="430" cy="80" r="6"/><circle cx="560" cy="150" r="9"/><circle cx="700" cy="90" r="7"/>
          <circle cx="760" cy="240" r="11"/><circle cx="620" cy="300" r="7"/><circle cx="880" cy="200" r="10"/>
          <circle cx="1000" cy="120" r="6"/><circle cx="1120" cy="260" r="8"/><circle cx="960" cy="380" r="7"/>
          <circle cx="800" cy="440" r="9"/><circle cx="1240" cy="180" r="6"/><circle cx="1360" cy="320" r="8"/>
          <circle cx="1180" cy="440" r="7"/><circle cx="1400" cy="500" r="6"/><circle cx="1050" cy="520" r="8"/>
        </g>
        <!-- 打开的书 -->
        <g stroke="rgba(255,255,255,.18)" stroke-width="1.4">
          <path d="M70 640 q65 -26 130 0 q65 -26 130 0 v120 q-65 -24 -130 2 q-65 -26 -130 -2 z"/>
          <path d="M200 640 v122"/>
          <path d="M92 674 q54 -18 96 2 M92 700 q54 -18 96 2 M92 726 q40 -13 72 0"/>
          <path d="M214 676 q54 -20 96 -2 M214 702 q54 -20 96 -2 M214 728 q40 -13 72 -1"/>
          <path d="M70 640 q65 -26 130 0 q65 -26 130 0" stroke="rgba(255,255,255,.28)"/>
        </g>
        <!-- 第二本叠放的书 -->
        <g stroke="rgba(255,255,255,.12)" stroke-width="1.3">
          <path d="M96 596 q52 -20 104 0 q52 -20 104 0 v16 q-52 -18 -104 0 q-52 -20 -104 0 z"/>
          <path d="M96 596 v16 M200 596 v16 M304 596 v16"/>
        </g>
        <!-- 公式 / 知识符号线条 -->
        <g stroke="rgba(255,255,255,.13)" stroke-width="1.3">
          <path d="M420 600 h150 M420 630 h100 M420 660 h130 M420 686 h90"/>
          <circle cx="470" cy="740" r="22"/><path d="M458 740 h24 M470 728 v24"/>
          <path d="M528 736 l14 18 26 -38"/>
          <path d="M430 766 h170 M430 792 h120"/>
          <path d="M420 600 v210"/>
        </g>
        <!-- 网格刻度线（铺满整页） -->
        <g stroke="rgba(255,255,255,.07)" stroke-width="1">
          <path d="M330 560 v300 M380 560 v300 M430 560 v300 M480 560 v300 M530 560 v300 M580 560 v300 M630 560 v300"/>
          <path d="M330 580 h300 M330 630 h300 M330 680 h300 M330 730 h300 M330 780 h300 M330 830 h300"/>
          <path d="M1050 600 v260 M1150 600 v260 M1250 600 v260 M1350 600 v260 M1450 600 v260"/>
          <path d="M1050 660 h400 M1050 720 h400 M1050 780 h400 M1050 840 h400"/>
        </g>
      </svg>
    <div class="auth-side">
      <span class="deco"></span><span class="deco2"></span>
      <div class="auth-inner">
        <div class="brand">
          <div class="name">教学辅助系统<span>TEACHING ASSISTANT</span></div>
        </div>
        <h1>加入我们<br>开启<em>智慧教学</em></h1>
        <p class="lead">创建账号，即可使用课程资源管理、智能题库、在线考试与学情分析等全部功能。</p>
        <ul class="features">
          <li>课程资源与知识图谱，知识点一目了然</li>
          <li>智能题库与组卷，在线作答实时出分</li>
          <li>学情数据分析，生成个性化学习建议</li>
        </ul>
      </div>
      <div class="foot">© 2026 教学辅助系统 · 让教与学更简单</div>
    </div>
  
    <div class="auth-panel">
      <div class="auth-box">
        <h2>创建账号</h2>
        <div class="sub">填写以下信息完成注册，邮箱为必填项</div>
        <form id="regForm" novalidate>
          <div class="alert" id="alert"><span class="dot"></span><span id="alertText"></span></div>
  
          <div class="field" id="fName">
            <div class="input-wrap">
              <span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.5"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/></svg></span>
              <input class="input" id="name" type="text" placeholder=" ">
              <span class="float-label"><span class="req">*</span>姓名</span>
            </div>
            <div class="err">请输入姓名</div>
          </div>
  
          <div class="field" id="fEmail">
            <div class="input-wrap">
              <span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg></span>
              <input class="input" id="email" type="text" placeholder=" ">
              <span class="float-label"><span class="req">*</span>邮箱</span>
            </div>
            <div class="err">请输入正确的邮箱地址</div>
            <div class="hint" id="emailHint">邮箱将作为登录账号，请确保真实有效</div>
          </div>
  
          <div class="field" id="fEmailCode">
            <div class="input-wrap has-action">
              <span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg></span>
              <input class="input" id="emailCode" type="text" placeholder=" " maxlength="6">
              <span class="float-label"><span class="req">*</span>邮箱验证码</span>
              <button class="send-btn" id="sendCode" type="button">发送验证码</button>
            </div>
            <div class="err">请输入邮箱验证码</div>
            <div class="hint" id="codeHint">先填写邮箱，再点击发送验证码</div>
          </div>
  
          <div class="field" id="fCaptcha">
            <div class="input-wrap has-action">
              <span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 20 6v6c0 5-3.4 8-8 9.5C7.4 20 4 17 4 12V6l8-3.5Z"/><path d="m9 12 2 2 4-4"/></svg></span>
              <input class="input" id="captcha" type="text" placeholder=" " maxlength="4">
              <span class="float-label"><span class="req">*</span>图形验证码</span>
              <canvas class="captcha-img" id="captchaImg" width="112" height="40" title="点击刷新验证码"></canvas>
            </div>
            <div class="err">请输入图形验证码</div>
            <div class="captcha-tip" id="captchaRefresh">看不清？点击图片刷新</div>
          </div>
  
          <div class="field" id="fPwd">
            <div class="input-wrap">
              <span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg></span>
              <input class="input" id="pwd" type="password" placeholder=" ">
              <span class="float-label"><span class="req">*</span>密码（至少 6 位）</span>
            </div>
            <div class="err">密码至少 6 位</div>
          </div>
  
          <div class="field" id="fPwd2">
            <div class="input-wrap">
              <span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m4 12 5 5L20 6"/></svg></span>
              <input class="input" id="pwd2" type="password" placeholder=" ">
              <span class="float-label"><span class="req">*</span>确认密码</span>
            </div>
            <div class="err">两次密码不一致</div>
          </div>
  
          <button class="btn wide" type="submit">注册</button>
        </form>
        <div class="auth-foot">已有账号？<a href="index.html">返回登录</a></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoStudent_Register' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


