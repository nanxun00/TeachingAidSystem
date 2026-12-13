<template>
  <div class="card">
    <div class="brand">
      <div class="in">
        <span class="badge">教师端 · TEACHER PORTAL</span>
        <h1>教学辅助<span>系统</span></h1>
        <p>管理班级与学生，维护知识库与题库，用 AI 洞察每一位学生的学习状况。</p>
      </div>
    </div>
    <div class="formbox">
      <h2>登录教师端</h2>
      <div class="sub">请使用教师账号登录以继续</div>
      <form id="fLogin" autocomplete="off">
        <div class="field"><label>账号</label><input class="input" id="user" placeholder="请输入教师账号"></div>
        <div class="field"><label>密码</label><input class="input" type="password" id="pass" placeholder="请输入密码"></div>
        <div class="field">
          <label>验证码</label>
          <div class="captcha-row">
            <input class="input" id="captchaInput" placeholder="请输入右侧字符" maxlength="4">
            <canvas id="captcha" width="112" height="42" title="点击更换验证码"></canvas>
          </div>
        </div>
        <div class="row"><label class="chk"><input type="checkbox" id="remember"> 记住我</label></div>
        <button class="btn" type="submit" id="submit">登 录</button>
        <div class="err" id="err"></div>
      </form>
      <div class="demo">演示账号：<b>teacher</b> / <b>teacher123</b>（验证码按右侧图片字符填写）</div>
      <div class="foot">教学辅助系统 · 教师工作台</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'


defineOptions({ name: 'ProtoTeacher_Login' })

onMounted(() => {

  runProtoPage('', String(pageJs))
})
</script>


