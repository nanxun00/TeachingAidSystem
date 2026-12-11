<template>
  <div class="shell" style="flex-direction: column">
    <header class="topbar">
      <div class="row" style="gap: 18px">
        <div class="strong" style="font-size: 17px">教学辅助系统 <span class="tag tag-blue">教师端</span></div>
        <nav class="topnav">
          <a v-for="n in nav" :key="n.path" :class="{ active: route.path === n.path }" @click="go(n.path)">{{ n.name }}</a>
        </nav>
      </div>
      <div class="top-right">
        <div class="avatar">{{ user.name.slice(0, 1) }}</div>
        <span class="small muted">{{ user.name }}</span>
        <button class="btn btn-sm" @click="go('/teacher/login.html')">退出</button>
      </div>
    </header>
    <main class="page"><slot /></main>
  </div>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { teacherStore } from '@/stores/demoData'

defineProps<{ title: string }>()
const route = useRoute()
const router = useRouter()
const user = teacherStore.currentUser
const go = (path: string) => router.push(path)
const nav = [
  { name: '工作台', path: '/teacher/index.html' },
  { name: '班级学生', path: '/teacher/classes.html' },
  { name: '知识库', path: '/teacher/knowledge.html' },
  { name: '题库试卷', path: '/teacher/question-bank.html' },
  { name: '个人空间', path: '/teacher/profile.html' },
]
</script>
