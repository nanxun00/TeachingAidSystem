/**
 * 统一退出：清服务端会话 + 清本地登录态（含原型注入的假登录态），再回统一入口。
 */
import { adminLogout } from '@/api/system'
import { studentLogout, teacherLogout } from '@/api/edu'
import type { TokenScope } from '@/api/request'

const TOKEN_KEYS: Record<TokenScope, string> = {
  admin: 'admin_token',
  teacher: 'teacher_token',
  student: 'student_token',
}

// protoRuntime 会为原型页注入假登录态，退出时必须一并清理，否则会「退出后又自动登录」
const PROTO_AUTH_KEYS = ['edu_token', 'ca_auth_v2', 'teacher_auth_v1', 'study_auth']

export const clearAllAuth = (scope: TokenScope) => {
  localStorage.removeItem(TOKEN_KEYS[scope])
  PROTO_AUTH_KEYS.forEach((key) => localStorage.removeItem(key))
  try {
    Object.keys(sessionStorage)
      .filter((key) => /auth|token/i.test(key))
      .forEach((key) => sessionStorage.removeItem(key))
  } catch { /* 忽略隐私模式下的存储异常 */ }
}

/**
 * 退出：先同步清本地登录态（保证点击后立即跳转、不被后端接口阻塞），
 * 再把"通知后端登出"放到后台异步执行，成功失败都不影响本地退出。
 */
export const logoutToHome = (scope: TokenScope) => {
  // 1) 先清本地态，这一步是同步的，点下去立即生效
  clearAllAuth(scope)
  // 2) 后台通知后端，不 await、不阻塞跳转
  const apis = { admin: adminLogout, teacher: teacherLogout, student: studentLogout }
  try {
    void Promise.race([
      apis[scope](),
      new Promise<void>((_, reject) => window.setTimeout(() => reject(new Error('timeout')), 1200)),
    ]).catch(() => { /* 退出接口失败/超时均忽略，本地已退出 */ })
  } catch { /* 同步异常也忽略 */ }
}
