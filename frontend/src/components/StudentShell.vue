<template>
  <div class="shell-root" :class="shellClass">
    <header class="topbar">
      <span class="wordmark">教学辅助系统</span>
      <nav class="top-nav">
        <a v-for="n in nav" :key="n.path" :class="{ active: route.path === n.path }" @click="go(n.path)">{{ n.name }}</a>
      </nav>
      <slot name="topbar-main" />
      <span class="spacer"></span>
      <slot name="topbar-extra" />
      <a class="space-link" style="display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border-radius:999px;background:#eaf1ff;color:#2563eb;font-size:12.5px;font-weight:600;text-decoration:none" @click="go('/student/profile')"><span style="width:20px;height:20px;border-radius:50%;background:linear-gradient(135deg,#4080ff,#165dff);color:#fff;display:inline-grid;place-items:center;font-size:11px">{{ user.name.charAt(0) }}</span>{{ user.name }} · 个人空间</a>
    </header>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { studentStore } from '@/stores/demoData'

defineProps<{ title?: string }>()
const route = useRoute()
const router = useRouter()
const user = studentStore.currentUser
const go = (path: string) => router.push(path)
const shellClass = computed(() => ({
  'shell-full': route.path === '/student/paper-gen',
  'shell-sticky': route.path === '/student/profile' || route.path === '/student/learning-analysis',
  'shell-wide-nav': route.path === '/student/knowledge' || route.path === '/student/graph',
}))
const nav = [
  { name: '知识库管理', path: '/student/knowledge' },
  { name: '知识图谱', path: '/student/graph' },
  { name: '题库管理', path: '/student/question-bank' },
  { name: '智能组卷', path: '/student/paper-gen' },
  { name: '测试中心', path: '/student/test-center' },
  { name: '学情分析', path: '/student/learning-analysis' },
]
</script>

<style scoped src="@/styles/student/shell.css"></style>
