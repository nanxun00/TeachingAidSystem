/**
 * 原型页面运行时。
 * - 页面可直接访问：注入登录态 + 覆盖 requireLogin，彻底禁止强制跳登录
 * - 原型 xxx.html 跳转映射为 #/端/xxx.html（单一 Router 的端前缀路径）
 */
const loaded: Record<string, boolean> = {}
let clickHooked = false

declare global {
  interface Window { ADM?: any; A?: any; T?: any }
}

function currentEnd(): string {
  const h = location.hash || ''
  if (h.startsWith('#/teacher/')) return 'teacher'
  if (h.startsWith('#/student/')) return 'student'
  return 'admin'
}

/** 注入登录态：没有登录态时原型 requireLogin 会强制跳登录页 */
function injectAuth(end: string) {
  try {
    const now = Date.now()
    if (end === 'admin' && !localStorage.getItem('ca_auth_v2')) {
      localStorage.setItem('ca_auth_v2', JSON.stringify({ id: '1', username: 'admin', nickname: '管理员', role: '超级管理员', ts: now }))
    }
    if (end === 'teacher' && !localStorage.getItem('teacher_auth_v1')) {
      localStorage.setItem('teacher_auth_v1', JSON.stringify({ id: 'T001', username: 'teacher', name: '测试教师', role: '教师', ts: now }))
    }
    if (end === 'student' && !localStorage.getItem('study_auth')) {
      localStorage.setItem('study_auth', JSON.stringify({ name: '测试学生', email: 'student@test.com', ts: now }))
    }
  } catch { /* 忽略 */ }
}

/** 重写 xxx.html 跳转为端内 hash 路由 */
function rewriteUrls(src: string, end: string): string {
  const base = end === 'admin' ? '#/admin/' : end === 'teacher' ? '#/teacher/' : '#/student/'
  return src.replace(
    /location\.(?:replace|href)\s*=\s*(['"])([^'"]+\.html[^'"]*)\1/g,
    (_m, _q, file: string) => {
      // 禁止跳登录：requireLogin 失败时的 login.html 跳转直接忽略
      if (/(^|\/)login\.html/.test(file)) return 'void 0'
      return `location.hash='${base}${file}'`
    },
  )
}

/** 覆盖 requireLogin 恒真，彻底删除强制登录跳转 */
function disableLoginGuard(end: string) {
  const w = window
  if (end === 'admin' && w.ADM) w.ADM.requireLogin = () => true
  if (end === 'teacher' && w.T) w.T.requireLogin = () => true
}

function hookLinks() {
  if (clickHooked) return
  clickHooked = true
  document.addEventListener('click', (e) => {
    const target = e.target as HTMLElement
    const a = target && target.closest ? target.closest('a') : null
    if (!a) return
    const href = a.getAttribute('href') || ''
    if (!/\.html/.test(href)) return
    e.preventDefault()
    if (/(^|\/)login\.html/.test(href)) return
    const end = currentEnd()
    const base = end === 'admin' ? '#/admin/' : end === 'teacher' ? '#/teacher/' : '#/student/'
    location.hash = base + href
  })
}

export function runProtoPage(commonJs: string, pageJs: string): void {
  const end = currentEnd()
  injectAuth(end)
  if (!loaded[end]) {
    if (commonJs) {
      try {
        new Function(rewriteUrls(commonJs, end))()
      } catch (e) {
        console.error('[proto] common.js 执行失败', e)
      }
    }
    disableLoginGuard(end)
    loaded[end] = true
  }
  hookLinks()
  if (pageJs) {
    try {
      new Function(rewriteUrls(pageJs, end))()
    } catch (e) {
      console.error('[proto] page.js 执行失败', e)
    }
  }
}
