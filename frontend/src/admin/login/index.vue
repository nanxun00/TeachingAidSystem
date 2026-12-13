<template>
  <div class="login-page">
    <div class="login-bg-circle" style="width:420px;height:420px;background:#c9dcff;top:-120px;left:-100px"></div>
    <div class="login-bg-circle" style="width:300px;height:300px;background:#b8d0ff;bottom:-100px;right:-60px"></div>
    <div class="login-box">
      <div class="login-banner">
        <h1>教学辅助系统<br>让教与学更简单</h1>
        <p>从课程资源到知识图谱，从智能题库到自动阅卷，一站式串联教学全流程，用数据驱动每一个教学决策。</p>
      </div>
      <div class="login-form">
        <h2>管理员登录</h2>
        <div id="alert"></div>
        <form id="form" novalidate style="margin-top:24px">
          <div class="field"><input class="input" id="username" placeholder="请输入用户名"></div>
          <div class="field"><input class="input" id="password" type="password" placeholder="请输入密码"></div>
          <div class="field captcha-row">
            <input class="input" id="captcha" placeholder="请输入验证码" maxlength="4">
            <div class="captcha-img" id="captchaImg" title="点击刷新"><span>验证码</span></div>
          </div>
          <div style="display:flex;align-items:center;font-size:12px;margin:4px 0 20px">
            <label class="check-line"><input type="checkbox" id="remember" checked>记住我</label>
          </div>
          <button class="btn btn-primary" type="submit" id="submit">立即登录</button>
        </form>
        <div style="margin-top:16px;padding:10px 12px;background:var(--primary-soft);border-radius:8px;font-size:12px;color:var(--muted)">演示账号：<b style="color:var(--primary)">admin</b> / <b style="color:var(--primary)">admin123</b></div>
      </div>
    </div>
    <div class="login-foot">教学辅助系统后台</div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoAdmin_Login' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


