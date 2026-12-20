import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { getTokenByScope } from '@/api/request'

const pageRoutes: RouteRecordRaw[] = [
  { path: '/', redirect: '/teacher/login' },
  { path: '/index.html', redirect: '/teacher/login' },

  // 管理端
  { path: '/admin/login', name: 'admin-login', component: () => import('@/admin/login.vue') },
  { path: '/admin/index', name: 'admin-index', component: () => import('@/admin/index.vue') },
  { path: '/admin/analysis', name: 'admin-analysis', component: () => import('@/admin/analysis.vue') },
  { path: '/admin/api-doc', name: 'admin-api-doc', component: () => import('@/admin/api-doc.vue') },
  { path: '/admin/config', name: 'admin-config', component: () => import('@/admin/config.vue') },
  { path: '/admin/file', name: 'admin-file', component: () => import('@/admin/file.vue') },
  { path: '/admin/log', name: 'admin-log', component: () => import('@/admin/log.vue') },
  { path: '/admin/message', name: 'admin-message', component: () => import('@/admin/message.vue') },
  { path: '/admin/notice', name: 'admin-notice', component: () => import('@/admin/notice.vue') },
  { path: '/admin/profile', name: 'admin-profile', component: () => import('@/admin/profile.vue') },
  { path: '/admin/user', name: 'admin-user', component: () => import('@/admin/user.vue') },

  // 教师端
  { path: '/teacher/login', name: 'teacher-login', component: () => import('@/teacher/login.vue') },
  { path: '/teacher/index', name: 'teacher-index', component: () => import('@/teacher/index.vue') },
  { path: '/teacher/classes', name: 'teacher-classes', component: () => import('@/teacher/classes.vue') },
  { path: '/teacher/knowledge', name: 'teacher-knowledge', component: () => import('@/teacher/knowledge.vue') },
  { path: '/teacher/profile', name: 'teacher-profile', component: () => import('@/teacher/profile.vue') },
  { path: '/teacher/question-bank', name: 'teacher-question-bank', component: () => import('@/teacher/question-bank.vue') },

  // 学生端
  { path: '/student/index', name: 'student-login', component: () => import('@/student/index.vue') },
  { path: '/student/login', redirect: '/student/index' },
  { path: '/student/register', name: 'student-register', component: () => import('@/student/register.vue') },
  { path: '/student/knowledge', name: 'student-knowledge', component: () => import('@/student/knowledge.vue') },
  { path: '/student/graph', name: 'student-graph', component: () => import('@/student/graph.vue') },
  { path: '/student/question-bank', name: 'student-question-bank', component: () => import('@/student/question-bank.vue') },
  { path: '/student/paper-gen', name: 'student-paper-gen', component: () => import('@/student/paper-gen.vue') },
  { path: '/student/test-center', name: 'student-test-center', component: () => import('@/student/test-center.vue') },
  { path: '/student/test-take', name: 'student-test-take', component: () => import('@/student/test-take.vue') },
  { path: '/student/test-result', name: 'student-test-result', component: () => import('@/student/test-result.vue') },
  { path: '/student/learning-analysis', name: 'student-learning-analysis', component: () => import('@/student/learning-analysis.vue') },
  { path: '/student/ai-report-demo', name: 'student-ai-report-demo', component: () => import('@/student/ai-report-demo.vue') },
  { path: '/student/profile', name: 'student-profile', component: () => import('@/student/profile.vue') },
]

// 兼容旧地址：旧 .html 路由自动跳到无后缀地址
const legacyRoutes: RouteRecordRaw[] = [
  { path: '/admin/login.html', redirect: '/admin/login' },
  { path: '/admin/index.html', redirect: '/admin/index' },
  { path: '/admin/analysis.html', redirect: '/admin/analysis' },
  { path: '/admin/api-doc.html', redirect: '/admin/api-doc' },
  { path: '/admin/config.html', redirect: '/admin/config' },
  { path: '/admin/file.html', redirect: '/admin/file' },
  { path: '/admin/log.html', redirect: '/admin/log' },
  { path: '/admin/message.html', redirect: '/admin/message' },
  { path: '/admin/notice.html', redirect: '/admin/notice' },
  { path: '/admin/profile.html', redirect: '/admin/profile' },
  { path: '/admin/user.html', redirect: '/admin/user' },

  { path: '/teacher/login.html', redirect: '/teacher/login' },
  { path: '/teacher/index.html', redirect: '/teacher/index' },
  { path: '/teacher/classes.html', redirect: '/teacher/classes' },
  { path: '/teacher/knowledge.html', redirect: '/teacher/knowledge' },
  { path: '/teacher/profile.html', redirect: '/teacher/profile' },
  { path: '/teacher/question-bank.html', redirect: '/teacher/question-bank' },

  { path: '/student/index.html', redirect: '/student/index' },
  { path: '/student/login.html', redirect: '/student/index' },
  { path: '/student/register.html', redirect: '/student/register' },
  { path: '/student/knowledge.html', redirect: '/student/knowledge' },
  { path: '/student/graph.html', redirect: '/student/graph' },
  { path: '/student/question-bank.html', redirect: '/student/question-bank' },
  { path: '/student/paper-gen.html', redirect: '/student/paper-gen' },
  { path: '/student/test-center.html', redirect: '/student/test-center' },
  { path: '/student/test-take.html', redirect: '/student/test-take' },
  { path: '/student/test-result.html', redirect: '/student/test-result' },
  { path: '/student/learning-analysis.html', redirect: '/student/learning-analysis' },
  { path: '/student/ai-report-demo.html', redirect: '/student/ai-report-demo' },
  { path: '/student/profile.html', redirect: '/student/profile' },
]

const router = createRouter({
  history: createWebHistory(),
  routes: [
    ...pageRoutes,
    ...legacyRoutes,
    { path: '/:pathMatch(.*)*', redirect: '/teacher/login' },
  ],
  scrollBehavior: () => ({ left: 0, top: 0 }),
})

router.beforeEach((to) => {
  const path = to.path
  if (path.startsWith('/admin') && path !== '/admin/login' && !getTokenByScope('admin')) return '/admin/login'
  if (path.startsWith('/teacher') && path !== '/teacher/login' && !getTokenByScope('teacher')) return '/teacher/login'
  if (path.startsWith('/student') && path !== '/student/index' && path !== '/student/register' && !getTokenByScope('student')) return '/student/index'
  return true
})

export default router
