import { adminStore } from '@/stores/demoData'
import * as systemApi from './system'

type AnyObj = Record<string, any>

const listOf = (res: any): any[] => {
  if (Array.isArray(res)) return res
  if (Array.isArray(res?.list)) return res.list
  if (Array.isArray(res?.records)) return res.records
  if (Array.isArray(res?.data?.list)) return res.data.list
  if (Array.isArray(res?.data?.records)) return res.data.records
  return []
}

const statusName = (value: any) => Number(value) === 1 ? '正常' : '停用'

/** 从系统接口加载管理端页面数据；未登录或接口不可用时保持空列表 */
export async function connectAdmin(): Promise<boolean> {
  try {
    const [users, notices, logsRaw] = await Promise.all([
      systemApi.listUsers({ size: 100 }),
      systemApi.listSystemNotices({ size: 100 }),
      systemApi.listLogs({ size: 100 }),
    ])

    adminStore.users = listOf(users).map((u: any) => ({
      id: String(u.id),
      username: u.username || '',
      nickname: u.nickname || '',
      gender: Number(u.gender) === 1 ? '男' : Number(u.gender) === 2 ? '女' : '',
      status: statusName(u.status),
      category: u.category || '',
      roles: u.roleNames ? String(u.roleNames).split(',') : (u.roleCodes || []),
      phone: u.phone || '',
      email: u.email || '',
      description: u.description || '',
      createTime: new Date(u.createTime || Date.now()).getTime(),
    })) as any

    const scopeName = (v: any) => Number(v) === 2 ? '指定用户' : '全部'
    const typeName = (v: any) => String(v) === '2' ? '通知' : String(v) === '3' ? '资源更新' : '公告'
    const methodName = (v: any) => Number(v) === 1 ? '站内信' : Number(v) === 2 ? '弹窗' : Number(v) === 3 ? '邮件' : String(v)
    adminStore.notices = listOf(notices).map((n: any) => ({
      id: String(n.id),
      title: n.title || '',
      type: typeName(n.type),
      createUserString: n.createUserString || n.create_user_string || '系统管理员',
      noticeScope: scopeName(n.noticeScope ?? n.notice_scope),
      noticeMethods: (() => {
        const v = n.noticeMethods ?? n.notice_methods
        const arr = Array.isArray(v) ? v : (typeof v === 'string' ? (() => { try { const a = JSON.parse(v); return Array.isArray(a) ? a : [v] } catch { return v.split(',').filter(Boolean) } })() : [])
        return arr.map(methodName)
      })(),
      status: Number(n.status) === 3 ? '已发布' : Number(n.status) === 2 ? '待发布' : '草稿',
      isTiming: n.isTiming ? '是' : '否',
      publishTime: n.publishTime ? new Date(n.publishTime).getTime() : 0,
      content: n.content || '',
    })) as any

    const logs = listOf(logsRaw)
    adminStore.loginLogs = logs.filter((l: any) => String(l.module || '').includes('登录')).map((l: any) => ({
      id: String(l.id), user: l.createUserString || String(l.createUser || ''), action: l.description || '',
      status: Number(l.status) === 1 ? '成功' : '失败', ip: l.ip || '', place: l.address || '',
      browser: l.browser || '', os: l.os || '', ts: new Date(l.createTime || Date.now()).getTime(),
    })) as any
    adminStore.opLogs = logs.filter((l: any) => !String(l.module || '').includes('登录')).map((l: any) => ({
      id: String(l.id), user: l.createUserString || String(l.createUser || ''), action: l.description || '',
      status: Number(l.status) === 1 ? '成功' : '失败', ip: l.ip || '', place: l.address || '',
      browser: l.browser || '', os: l.os || '', module: l.module || '', content: l.description || '',
      cost: l.timeTaken ?? 0, ts: new Date(l.createTime || Date.now()).getTime(),
    })) as any

    return true
  } catch {
    return false
  }
}
