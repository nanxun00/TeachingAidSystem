<template>
  <div class="shell" style="flex-direction: column">
    <header class="topbar">
      <div class="row" style="gap: 18px">
        <div class="strong" style="font-size: 17px">教学辅助系统 <span class="tag tag-purple">学生端</span></div>
        <nav class="topnav">
          <a v-for="n in nav" :key="n.path" :class="{ active: route.path === n.path }" @click="go(n.path)">{{ n.name }}</a>
        </nav>
      </div>
      <div class="top-right">
        <div class="avatar">{{ user.name.slice(0, 1) }}</div>
        <span class="small muted">{{ user.name }}</span>
        <button class="btn btn-sm" @click="go('/student/index.html')">退出</button>
      </div>
    </header>
    <main class="page"><slot /></main>
  </div>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { studentStore } from '@/stores/demoData'

defineProps<{ title: string }>()
const route = useRoute()
const router = useRouter()
const user = studentStore.currentUser
const go = (path: string) => router.push(path)
const nav = [
  { name: '知识库', path: '/student/knowledge.html' },
  { name: '知识图谱', path: '/student/graph.html' },
  { name: '题库', path: '/student/question-bank.html' },
  { name: '智能组卷', path: '/student/paper-gen.html' },
  { name: '测试中心', path: '/student/test-center.html' },
  { name: '学情分析', path: '/student/learning-analysis.html' },
  { name: '个人空间', path: '/student/profile.html' },
]
</script>
