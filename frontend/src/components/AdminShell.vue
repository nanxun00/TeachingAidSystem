<template>
  <div class="shell">
    <aside class="side">
      <div class="side-logo">教学辅助系统</div>
      <nav class="side-nav">
        <div v-for="g in nav" :key="g.title" class="nav-group">
          <div class="nav-group-title">{{ g.title }}</div>
          <div
            v-for="item in g.items" :key="item.path"
            class="nav-item" :class="{ active: route.path === item.path }"
            @click="go(item.path)"
          >
            <span class="ico">{{ item.icon }}</span>{{ item.name }}
          </div>
        </div>
      </nav>
      <div class="side-foot">教学辅助系统 · 管理后台 v1.2</div>
    </aside>
    <div class="main">
      <header class="topbar">
        <div class="crumb">管理后台 / <b>{{ title }}</b></div>
        <div class="top-right">
          <span class="small muted">{{ user.nickname }}</span>
          <div class="avatar">{{ user.nickname.slice(0, 1) }}</div>
          <button class="btn btn-sm" @click="go('/admin/profile')">个人中心</button>
          <SessionActions scope="admin" />
        </div>
      </header>
      <main class="page"><slot /></main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import SessionActions from './SessionActions.vue'
import { adminStore } from '@/stores/demoData'

defineProps<{ title: string }>()
const route = useRoute()
const router = useRouter()
const user = adminStore.currentUser
const go = (path: string) => router.push(path)

const nav = [
  { title: '工作台', items: [
    { name: '工作台', path: '/admin/index', icon: '⌂' },
    { name: '数据分析', path: '/admin/analysis', icon: '▤' },
  ] },
  { title: '教学系统管理', items: [
    { name: '用户管理', path: '/admin/user', icon: '♙' },
    { name: '文件管理', path: '/admin/file', icon: '▣' },
    { name: '通知公告', path: '/admin/notice', icon: '✦' },
  ] },
  { title: '个人与消息', items: [
    { name: '公告信息中心', path: '/admin/message', icon: '✉' },
    { name: '个人中心', path: '/admin/profile', icon: '☺' },
  ] },
  { title: '系统', items: [
    { name: '系统配置', path: '/admin/config', icon: '⚙' },
    { name: '系统日志', path: '/admin/log', icon: '▦' },
    { name: '接口文档', path: '/admin/api-doc', icon: 'ⓘ' },
  ] },
]
</script>
