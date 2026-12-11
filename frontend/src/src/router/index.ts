import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/admin/login.html' },

  // 管理端 12 页
  { path: '/admin/login.html', name: 'admin-login', component: () => import('@/admin/login.vue') },
  { path: '/admin/index.html', name: 'admin-index', component: () => import('@/admin/index.vue') },
  { path: '/admin/analysis.html', name: 'admin-analysis', component: () => import('@/admin/analysis.vue') },
  { path: '/admin/api-doc.html', name: 'admin-api-doc', component: () => import('@/admin/api-doc.vue') },
  { path: '/admin/config.html', name: 'admin-config', component: () => import('@/admin/config.vue') },
  { path: '/admin/file.html', name: 'admin-file', component: () => import('@/admin/file.vue') },
  { path: '/admin/log.html', name: 'admin-log', component: () => import('@/admin/log.vue') },
  { path: '/admin/message.html', name: 'admin-message', component: () => import('@/admin/message.vue') },
  { path: '/admin/notice.html', name: 'admin-notice', component: () => import('@/admin/notice.vue') },
  { path: '/admin/profile.html', name: 'admin-profile', component: () => import('@/admin/profile.vue') },
  { path: '/admin/role.html', name: 'admin-role', component: () => import('@/admin/role.vue') },
  { path: '/admin/user.html', name: 'admin-user', component: () => import('@/admin/user.vue') },

  // 教师端 6 页
  { path: '/teacher/login.html', name: 'teacher-login', component: () => import('@/teacher/login.vue') },
  { path: '/teacher/index.html', name: 'teacher-index', component: () => import('@/teacher/index.vue') },
  { path: '/teacher/classes.html', name: 'teacher-classes', component: () => import('@/teacher/classes.vue') },
  { path: '/teacher/knowledge.html', name: 'teacher-knowledge', component: () => import('@/teacher/knowledge.vue') },
  { path: '/teacher/profile.html', name: 'teacher-profile', component: () => import('@/teacher/profile.vue') },
  { path: '/teacher/question-bank.html', name: 'teacher-question-bank', component: () => import('@/teacher/question-bank.vue') },

  // 学生端 12 页（index 即登录页，另提供 login 别名）
  { path: '/student/index.html', name: 'student-login', component: () => import('@/student/index.vue') },
  { path: '/student/login.html', redirect: '/student/index.html' },
  { path: '/student/register.html', name: 'student-register', component: () => import('@/student/register.vue') },
  { path: '/student/knowledge.html', name: 'student-knowledge', component: () => import('@/student/knowledge.vue') },
  { path: '/student/graph.html', name: 'student-graph', component: () => import('@/student/graph.vue') },
  { path: '/student/question-bank.html', name: 'student-question-bank', component: () => import('@/student/question-bank.vue') },
  { path: '/student/paper-gen.html', name: 'student-paper-gen', component: () => import('@/student/paper-gen.vue') },
  { path: '/student/test-center.html', name: 'student-test-center', component: () => import('@/student/test-center.vue') },
  { path: '/student/test-take.html', name: 'student-test-take', component: () => import('@/student/test-take.vue') },
  { path: '/student/test-result.html', name: 'student-test-result', component: () => import('@/student/test-result.vue') },
  { path: '/student/learning-analysis.html', name: 'student-learning-analysis', component: () => import('@/student/learning-analysis.vue') },
  { path: '/student/ai-report-demo.html', name: 'student-ai-report-demo', component: () => import('@/student/ai-report-demo.vue') },
  { path: '/student/profile.html', name: 'student-profile', component: () => import('@/student/profile.vue') },
]

export default createRouter({
  history: createWebHashHistory(),
  routes,
})
