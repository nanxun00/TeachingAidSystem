<template>
  <div class="teacher-app page-root">
    <header class="topbar">
      <span class="wordmark">教学辅助系统<small>教师端</small></span>
      <nav class="top-nav">
        <a v-for="n in nav" :key="n.path" :class="{ active: route.path === n.path }" @click="go(n.path)">{{ n.name }}</a>
      </nav>
      <span class="spacer"></span>
      <a class="space-link" @click="go('/teacher/profile')">◉ 个人空间</a>
      <span class="who">{{ user.name }} 老师</span>
      <button class="btn btn-sm" @click="go('/teacher/login')">退出</button>
    </header>
    <main class="main"><slot /></main>
  </div>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { teacherStore } from '@/stores/demoData'

defineProps<{ title?: string }>()
const route = useRoute()
const router = useRouter()
const user = teacherStore.currentUser
const go = (path: string) => router.push(path)
const nav = [
  { name: '工作台', path: '/teacher/index' },
  { name: '班级学生', path: '/teacher/classes' },
  { name: '知识库', path: '/teacher/knowledge' },
  { name: '题库试卷', path: '/teacher/question-bank' },
]
</script>

<style scoped src="@/styles/teacher-common.css"></style>
