<template>
  <div class="shell-root student-shell" :class="[shellClass, { 'nav-collapsed': sidebarCollapsed }]">
    <AppSidebar brand="学生端" :sections="sections" :user="sidebarUser" show-logout @logout="doLogout" />
    <header class="topbar">
      <div class="top-user" @click="switchOpen = !switchOpen">
        <span class="top-avatar">{{ (user.name || '学').slice(0, 1) }}</span>
        <span class="top-name">{{ user.name }}<span class="top-role">（学生）</span></span>
        <div v-if="switchOpen" class="user-menu">
          <div class="um-head">
            <span class="um-avatar">{{ (user.name || '学').slice(0, 1) }}</span>
            <span class="um-meta"><b>{{ user.name }}</b><small>学生</small></span>
          </div>
          <div class="um-divider"></div>
          <a @click.stop="go('/teacher/login')"><SvgIcon name="switch-account" :size="15" />切换账号</a>
          <a @click.stop="go('/student/profile')"><SvgIcon name="user" :size="15" />个人中心</a>
        </div>
      </div>
      <button class="top-icon top-toggle" title="收起/展开侧栏" @click="toggleSidebar"><SvgIcon name="panel" :size="17" /></button>
      <MobileNav :sections="sections" profile-path="/student/profile" @logout="doLogout" />
      <slot name="topbar-main" />
      <span class="spacer"></span>
      <slot name="topbar-extra" />
    </header>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { studentStore } from '@/stores/demoData'
import { logoutToHome } from '@/utils/auth'
import { sidebarCollapsed, toggleSidebar } from '@/stores/sidebar'
import MobileNav from '@/components/MobileNav.vue'
import AppSidebar from '@/components/AppSidebar.vue'
import SvgIcon from '@/components/SvgIcon.vue'

defineProps<{ title?: string }>()
const route = useRoute()
const router = useRouter()
const user = studentStore.currentUser
const sidebarUser = computed(() => ({ name: user.name, email: user.email, role: '学生端' }))
const switchOpen = ref(false)
const go = (path: string) => { switchOpen.value = false; void router.push(path) }
const doLogout = async () => {
  await logoutToHome('student')
  router.push('/teacher/login')
}
const shellClass = computed(() => ({
  'shell-full': route.path === '/student/paper-gen',
  'shell-sticky': route.path === '/student/profile' || route.path === '/student/learning-analysis',
  'shell-wide-nav': route.path === '/student/knowledge' || route.path === '/student/graph',
}))
const sections = [
  { title: '学习空间', items: [
    { name: '知识库管理', path: '/student/knowledge', icon: 'book', tone: 'purple' },
    { name: '知识图谱', path: '/student/graph', icon: 'globe', tone: 'blue' },
    { name: '学情分析', path: '/student/learning-analysis', icon: 'chart', tone: 'green' },
  ] },
  { title: '练习与测评', items: [
    { name: '题库管理', path: '/student/question-bank', icon: 'paper', tone: 'orange' },
    { name: '智能组卷', path: '/student/paper-gen', icon: 'exam', tone: 'cyan' },
    { name: '测试中心', path: '/student/test-center', icon: 'dashboard', tone: 'red' },
  ] },
  { title: '个人', items: [
    { name: '个人空间', path: '/student/profile', icon: 'user', tone: 'gray' },
  ] },
]
</script>

<style scoped>
.student-shell { padding-left: 232px; transition: padding-left .2s; }
.student-shell.nav-collapsed { padding-left: 0; }
.shell-logout { margin-left: 8px; white-space: nowrap; }
.top-user { position: relative; display: inline-flex; align-items: center; gap: 9px; cursor: pointer; padding: 3px 6px; border-radius: 8px; transition: background .15s; }
.top-user:hover { background: #f7f5fc; }
.top-avatar { width: 30px; height: 30px; flex: 0 0 30px; border-radius: 50%; background: linear-gradient(135deg, #8b5cf6, #6d28d9); color: #fff; display: grid; place-items: center; font-size: 13px; font-weight: 700; box-shadow: 0 0 0 2px #ede9fe; }
.top-name { font-size: 13px; font-weight: 600; color: #1d2129; white-space: nowrap; }
.top-role { color: #2563eb; font-weight: 500; }
.top-icon { width: 32px; height: 32px; border: 1px solid #dbeafe; border-radius: 8px; background: #fff; color: #2563eb; display: grid; place-items: center; cursor: pointer; transition: background .15s, color .15s; }
.top-icon:hover { background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; }
.user-menu { position: absolute; left: 0; top: 42px; z-index: 80; background: #fff; border: 1px solid var(--line, #e5e6eb); border-radius: 10px; box-shadow: 0 12px 30px rgba(15,23,42,.14); padding: 6px; min-width: 168px; }
.um-head { display: flex; align-items: center; gap: 10px; padding: 8px 10px 6px; }
.um-avatar { width: 38px; height: 38px; flex: 0 0 38px; border-radius: 8px; background: linear-gradient(135deg, #8b5cf6, #6d28d9); color: #fff; display: grid; place-items: center; font-size: 16px; font-weight: 700; }
.um-meta { display: flex; flex-direction: column; line-height: 1.35; }
.um-meta b { font-size: 14px; font-weight: 700; color: #1d2129; }
.um-meta small { font-size: 12px; color: #2563eb; }
.um-divider { height: 1px; background: var(--line2, #f2f3f5); margin: 6px 4px; }
.user-menu a { display: flex; align-items: center; gap: 10px; padding: 9px 10px; border-radius: 6px; font-size: 13px; color: #374151; cursor: pointer; white-space: nowrap; }
.user-menu a:hover { background: #f5f3ff; color: #7c3aed; }
@media (max-width: 900px) {
  .student-shell { padding-left: 0; }
}
</style>

<style scoped src="@/styles/student/shell.css"></style>
