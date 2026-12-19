import { get, post, put, del, patch, request, download } from './request'
import JSEncrypt from 'jsencrypt'

type AnyObj = Record<string, any>

const RSA_PUBLIC_KEY = import.meta.env.VITE_LOGIN_PUBLIC_KEY || 'MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAM51dgYtMyF+tTQt80sfFOpSV27a7t9uaUVeFrdGiVxscuizE7H8SMntYqfn9lp8a5GH5P1/GGehVjUD2gF/4kcCAwEAAQ=='

export const encryptPassword = (raw: string): string => {
  const encrypt = new JSEncrypt()
  encrypt.setPublicKey(RSA_PUBLIC_KEY)
  const encrypted = encrypt.encrypt(raw)
  if (!encrypted) throw new Error('登录公钥无效或密码过长')
  return encrypted
}

/* ============ 认证与验证码 ============ */
export const adminLogin = (body: AnyObj) => post<AnyObj>('/auth/login', body)
export const adminRefresh = () => post<{ accessToken: string }>('/auth/refresh')
export const adminLogout = () => post<void>('/auth/logout')
export const getUserInfo = () => get<AnyObj>('/auth/user/info')
/** 真实图形验证码（后端 /captcha/image，受 LOGIN_CAPTCHA_ENABLED 控制） */
export const imageCaptcha = () => get<AnyObj>('/captcha/image')
export const getUserRoutes = () => get<any[]>('/auth/user/route')

/* ============ 工作台与数据分析（真实路径带 /dashboard/analysis/ 前缀） ============ */
export const dashboardNotice = () => get<any[]>('/dashboard/notice')
export const dashboardPv = (days = 30) => get<AnyObj>(`/dashboard/analysis/overview/pv`, { days })
export const dashboardIp = (days = 30) => get<AnyObj>(`/dashboard/analysis/overview/ip`, { days })
export const dashboardGeo = () => get<AnyObj>('/dashboard/analysis/geo')
export const dashboardOs = () => get<AnyObj>('/dashboard/analysis/os')
export const dashboardBrowser = () => get<AnyObj>('/dashboard/analysis/browser')
export const dashboardModule = () => get<AnyObj>('/dashboard/analysis/module')
export const dashboardTimeslot = () => get<AnyObj>('/dashboard/analysis/timeslot')
export const dashboardAccessTrend = (days = 30) => get<AnyObj>(`/dashboard/access/trend/${days}`)

/* ============ 用户管理 ============ */
export const listUsers = (params?: AnyObj) => get<AnyObj>('/system/user', params)
export const getUser = (id: string | number) => get<AnyObj>(`/system/user/${id}`)
export const addUser = (body: AnyObj) => post<AnyObj>('/system/user', body)
export const updateUser = (id: string | number, body: AnyObj) => put<AnyObj>(`/system/user/${id}`, body)
export const deleteUser = (ids: (string | number)[]) => del<void>(`/system/user/${ids.join(',')}`)
export const resetUserPassword = (id: string | number, newPassword?: string) =>
  patch<void>(`/system/user/${id}/password/reset`, newPassword ? { newPassword: encryptPassword(newPassword) } : undefined)
export const assignUserRole = (id: string | number, roleIds: (string | number)[]) => patch<void>(`/system/user/${id}/role`, { roleIds })
export const exportUsers = (params?: AnyObj) => download('/system/user/export', params)
export const userImportTemplate = () => get<Blob>('/system/user/import/template')
export const parseUserImport = (file: File) => { const fd = new FormData(); fd.append('file', file); return post<AnyObj>('/system/user/import/parse', fd) }
export const confirmUserImport = (importKey: string) => post<AnyObj>('/system/user/import', { importKey })
export const userDict = () => get<any[]>('/system/user/dict')

/* ============ 角色相关接口已移除，用户管理使用固定角色映射 ============ */
export const listMenus = (params?: AnyObj) => get<any[]>('/system/menu', params)
export const menuTree = () => get<any[]>('/system/menu/tree')
export const listDepts = (params?: AnyObj) => get<any[]>('/system/dept/tree', params)
export const dictData = (code: string) => get<any[]>(`/system/dict/data/${code}`)

/* ============ 系统公告（框架） ============ */
export const listSystemNotices = (params?: AnyObj) => get<AnyObj>('/system/notice', params)
export const addSystemNotice = (body: AnyObj) => post<AnyObj>('/system/notice', body)
export const updateSystemNotice = (id: string | number, body: AnyObj) => put<AnyObj>(`/system/notice/${id}`, body)
export const deleteSystemNotice = (ids: (string | number)[]) => del<void>(`/system/notice/${ids.join(',')}`)
export const publishSystemNotice = (id: string | number, status: number) => put<AnyObj>(`/system/notice/${id}/status`, { status })

/* ============ 消息中心（真实路径） ============ */
export const listMessages = (params?: AnyObj) => get<AnyObj>('/user/message', params)
export const readMessage = (id: string | number) => get<AnyObj>(`/user/message/${id}`)
export const markMessagesRead = (ids: (string | number)[]) => patch<void>('/user/message/read', { ids })
export const markAllMessagesRead = () => patch<void>('/user/message/readAll')
export const deleteMessage = (ids: (string | number)[]) => del<void>(`/user/message/${ids.join(',')}`)
export const unreadMessageCount = () => get<AnyObj>('/user/message/unread')
export const unreadNoticeCount = () => get<AnyObj>('/user/message/notice/unread')
export const listUserNotices = (params?: AnyObj) => get<AnyObj>('/user/message/notice', params)
export const getUserNotice = (id: string | number) => get<AnyObj>(`/user/message/notice/${id}`)

/* ============ 个人中心（真实路径为 PATCH，GET 走 /auth/user/info） ============ */
export const adminProfile = () => get<AnyObj>('/auth/user/info')
export const updateAdminProfile = (body: AnyObj) => patch<void>('/user/profile/basic/info', body)
export const updateAvatar = (file: File) => { const fd = new FormData(); fd.append('file', file); return patch<AnyObj>('/user/profile/avatar', fd) }
export const updatePassword = (body: AnyObj) => patch<void>('/user/profile/password', body)
export const updatePhone = (body: AnyObj) => patch<void>('/user/profile/phone', body)
export const updateEmail = (body: AnyObj) => patch<void>('/user/profile/email', body)

/* ============ 日志 ============ */
export const listLogs = (params?: AnyObj) => get<AnyObj>('/system/log', params)
export const getLog = (id: string | number) => get<AnyObj>(`/system/log/${id}`)
export const exportLogs = (type: 'login' | 'operation', params?: AnyObj) => download(`/system/log/export/${type}`, params)

/* ============ 文件与系统配置 ============ */
export const listFiles = (params?: AnyObj) => get<AnyObj>('/system/file', params)
export const uploadFile = (file: File) => { const fd = new FormData(); fd.append('file', file); return post<AnyObj>('/system/file/upload', fd) }
export const fileStatistics = () => get<AnyObj>('/system/file/statistics')
export const deleteFile = (ids: (string | number)[]) => del<void>(`/system/file/${ids.join(',')}`)
export const listOptions = (params?: AnyObj) => get<AnyObj>('/system/option', params)
export const saveOption = (body: AnyObj | AnyObj[]) => put<AnyObj>('/system/option', Array.isArray(body) ? body : [body])
export const resetOptions = (body: AnyObj) => patch<void>('/system/option/value', body)
export const listClients = (params?: AnyObj) => get<AnyObj>('/system/client', params)
export const saveClient = (id: string | number, body: AnyObj) => put<AnyObj>(`/system/client/${id}`, body)

/* ============ 教学公告（管理端） ============ */
export const listNoticeDict = () => get<any[]>('/system/dict/notice_status_enum')

/* 通用：需要自定义 header 的接口 */
export const requestWithHeader = <T = any>(method: string, path: string, body: unknown, headers: Record<string, string>) =>
  request<T>(method, path, { body, headers })
