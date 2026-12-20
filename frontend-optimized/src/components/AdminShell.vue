<template>
  <div class="shell admin-shell" :class="{ 'nav-collapsed': sidebarCollapsed }">
    <AppSidebar brand="管理员端" :sections="nav" :user="sidebarUser" show-logout @logout="doLogout" />
    <div class="main">
      <header class="topbar">
        <div class="top-right">
          <div class="top-user" @click="switchOpen = !switchOpen">
            <span class="top-avatar">{{ user.nickname.slice(0, 1) }}</span>
            <span class="top-name">{{ user.nickname }}<span class="top-role">（超级管理员）</span></span>
            <div v-if="switchOpen" class="user-menu">
              <div class="um-head">
                <span class="um-avatar">{{ user.nickname.slice(0, 1) }}</span>
                <span class="um-meta"><b>{{ user.nickname }}</b><small>超级管理员</small></span>
              </div>
              <div class="um-divider"></div>
              <a @click.stop="go('/teacher/login')"><SvgIcon name="switch-account" :size="15" />切换账号</a>
              <a @click.stop="go('/admin/profile')"><SvgIcon name="user" :size="15" />个人中心</a>
            </div>
          </div>
          <button class="top-icon top-toggle" title="收起/展开侧栏" @click="toggleSidebar"><SvgIcon name="panel" :size="17" /></button>
        </div>
        <span class="spacer"></span>
        <MobileNav :sections="nav" profile-path="/admin/profile" @logout="doLogout" />
      </header>
      <main class="page"><slot /></main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { adminStore } from '@/stores/demoData'
import { logoutToHome } from '@/utils/auth'
import { sidebarCollapsed, toggleSidebar } from '@/stores/sidebar'
import MobileNav from '@/components/MobileNav.vue'
import AppSidebar from '@/components/AppSidebar.vue'
import SvgIcon from '@/components/SvgIcon.vue'

defineProps<{ title: string }>()
const route = useRoute()
const router = useRouter()
const user = adminStore.currentUser
const sidebarUser = computed(() => ({ name: user.nickname, email: user.email, role: '管理员' }))
const switchOpen = ref(false)
const go = (path: string) => { switchOpen.value = false; void router.push(path) }
const doLogout = async () => {
  await logoutToHome('admin')
  router.push('/teacher/login')
}

const nav = [
  { title: '工作台', items: [
    { name: '工作台', path: '/admin/index', icon: 'dashboard', tone: 'purple' },
    { name: '数据分析', path: '/admin/analysis', icon: 'chart', tone: 'blue' },
  ] },
  { title: '教学系统管理', items: [
    { name: '用户管理', path: '/admin/user', icon: 'users', tone: 'cyan' },
    { name: '文件管理', path: '/admin/file', icon: 'file', tone: 'orange' },
    { name: '通知公告', path: '/admin/notice', icon: 'bell', tone: 'green' },
  ] },
  { title: '个人与消息', items: [
    { name: '公告信息中心', path: '/admin/message', icon: 'mail', tone: 'blue' },
    { name: '个人中心', path: '/admin/profile', icon: 'user', tone: 'gray' },
  ] },
  { title: '系统', items: [
    { name: '系统配置', path: '/admin/config', icon: 'gear', tone: 'slate' },
    { name: '系统日志', path: '/admin/log', icon: 'log', tone: 'slate' },
    { name: '接口文档', path: '/admin/api-doc', icon: 'info', tone: 'green' },
  ] },
]
</script>

<style scoped>
.admin-shell { padding-left: 232px; min-height: 100vh; background: #f7f5fc; transition: padding-left .2s; }
.admin-shell.nav-collapsed { padding-left: 0; }
.top-right { display: flex; align-items: center; gap: 12px; }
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
  .admin-shell { padding-left: 0; }
}
</style>
