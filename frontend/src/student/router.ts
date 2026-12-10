import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/index.html', name: 's-index', component: () => import('@/student/index/index.vue') },
  { path: '/register.html', name: 's-register', component: () => import('@/student/register/index.vue') },
  { path: '/learning-analysis.html', name: 's-learning-analysis', component: () => import('@/student/learning-analysis/index.vue') },
  { path: '/graph.html', name: 's-graph', component: () => import('@/student/graph/index.vue') },
  { path: '/knowledge.html', name: 's-knowledge', component: () => import('@/student/knowledge/index.vue') },
  { path: '/question-bank.html', name: 's-question-bank', component: () => import('@/student/question-bank/index.vue') },
  { path: '/paper-gen.html', name: 's-paper-gen', component: () => import('@/student/paper-gen/index.vue') },
  { path: '/test-center.html', name: 's-test-center', component: () => import('@/student/test-center/index.vue') },
  { path: '/test-take.html', name: 's-test-take', component: () => import('@/student/test-take/index.vue') },
  { path: '/test-result.html', name: 's-test-result', component: () => import('@/student/test-result/index.vue') },
  { path: '/ai-report-demo.html', name: 's-ai-report-demo', component: () => import('@/student/ai-report-demo/index.vue') },
  { path: '/profile.html', name: 's-profile', component: () => import('@/student/profile/index.vue') },
  { path: '/', redirect: '/index.html' },
  { path: '/:pathMatch(.*)*', redirect: '/index.html' },
]

export default routes
