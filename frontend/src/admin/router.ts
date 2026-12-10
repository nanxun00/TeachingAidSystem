import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/login.html', name: 'a-login', component: () => import('@/admin/login/index.vue') },
  { path: '/index.html', name: 'a-index', component: () => import('@/admin/index/index.vue') },
  { path: '/analysis.html', name: 'a-analysis', component: () => import('@/admin/analysis/index.vue') },
  { path: '/user.html', name: 'a-user', component: () => import('@/admin/user/index.vue') },
  { path: '/file.html', name: 'a-file', component: () => import('@/admin/file/index.vue') },
  { path: '/profile.html', name: 'a-profile', component: () => import('@/admin/profile/index.vue') },
  { path: '/message.html', name: 'a-message', component: () => import('@/admin/message/index.vue') },
  { path: '/notice.html', name: 'a-notice', component: () => import('@/admin/notice/index.vue') },
  { path: '/config.html', name: 'a-config', component: () => import('@/admin/config/index.vue') },
  { path: '/log.html', name: 'a-log', component: () => import('@/admin/log/index.vue') },
  { path: '/api-doc.html', name: 'a-api-doc', component: () => import('@/admin/api-doc/index.vue') },
  { path: '/', redirect: '/login.html' },
  { path: '/:pathMatch(.*)*', redirect: '/login.html' },
]

export default routes
