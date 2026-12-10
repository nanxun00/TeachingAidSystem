import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/login.html', name: 't-login', component: () => import('@/teacher/login/index.vue') },
  { path: '/index.html', name: 't-index', component: () => import('@/teacher/index/index.vue') },
  { path: '/classes.html', name: 't-classes', component: () => import('@/teacher/classes/index.vue') },
  { path: '/knowledge.html', name: 't-knowledge', component: () => import('@/teacher/knowledge/index.vue') },
  { path: '/question-bank.html', name: 't-question-bank', component: () => import('@/teacher/question-bank/index.vue') },
  { path: '/profile.html', name: 't-profile', component: () => import('@/teacher/profile/index.vue') },
  { path: '/', redirect: '/login.html' },
  { path: '/:pathMatch(.*)*', redirect: '/login.html' },
]

export default routes
