import { reactive } from 'vue'

/** 所有业务数据均由后端接口下发，本文件只保留类型定义和空状态容器 */
export const uid = () => Math.random().toString(36).slice(2, 10)
export const fmtDate = (ts?: number | string) => {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
export const fmtTime = (ts?: number | string) => {
  if (!ts) return ''
  const d = new Date(ts)
  return `${fmtDate(d)} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export interface User {
  id: string
  username: string
  nickname: string
  gender: string
  status: string
  category: string
  roles: string[]
  phone: string
  email: string
  description: string
  createTime: number
}
export interface Notice {
  id: string
  title: string
  type: string
  createUserString: string
  noticeScope: string
  noticeMethods: string[]
  status: string
  isTiming: string
  publishTime: number
  content: string
}
export interface Role {
  id: string
  name: string
  code: string
  sort: number
  status: string
  dataScope: number
  description: string
  sys: boolean
  perms: string[]
}
export interface LogItem {
  id: string
  user: string
  action: string
  status: string
  ip: string
  place: string
  browser: string
  os: string
  module?: string
  content?: string
  cost?: number
  ts: number
}
export interface Message {
  id: string
  title: string
  type: string
  status: string
  content: string
  ts: number
}
export interface Student {
  id: string
  name: string
  no: string
  email: string
}
export interface ClassInfo {
  id: string
  name: string
  desc: string
  createdAt: number
  students: Student[]
}
export interface Material {
  id: string
  classId: string
  cat: string
  type: string
  name: string
  size: string
  date: number
  content: string
  video?: string
  coverUrl?: string
  dur?: string
  durationSec?: number
}
export interface Question {
  id: string
  paper: string
  type: string
  point: string
  difficulty: string
  score: number
  stem: string
  options: string[]
  answer: string
  analysis: string
}
export interface ExamRecord {
  id: string
  studentId: string
  studentName: string
  paperId: string
  paperName: string
  ts: number
  score: number
  total: number
  accuracy: number
  duration: number
  items: { qid: string; type: string; point: string; correct: boolean; answer: string; score: number }[]
}

export const adminStore = reactive({
  currentUser: {
    username: '', nickname: '', phone: '', email: '', dept: '', role: '', createTime: '',
  },
  users: [] as User[],
  roles: [] as Role[],
  notices: [] as Notice[],
  loginLogs: [] as LogItem[],
  opLogs: [] as LogItem[],
  messages: [] as Message[],
  config: {} as Record<string, string | number | boolean>,
})

export const teacherStore = reactive({
  currentUser: { name: '', username: '', role: '', loginTime: '' },
  classes: [] as ClassInfo[],
  courses: [] as { id: string; classId: string; name: string }[],
  chapters: [] as { id: string; classId: string; course: string; name: string }[],
  cats: [] as { id: string; classId: string; chapter: string; name: string }[],
  materials: [] as Material[],
  questions: [] as Question[],
  papers: [] as { id: string; classId: string; name: string; subject: string; date: number; ids: string[] }[],
  records: [] as ExamRecord[],
  notices: [] as Notice[],
})

export const studentStore = reactive({
  currentUser: { id: '', classId: '', name: '', email: '', role: '', loginTime: '' },
  kb: {
    courses: [] as { id: string; name: string }[],
    chapters: [] as { id: string; course: string; name: string }[],
    cats: [] as { id: string; chapter: string; name: string }[],
    mats: [] as Material[],
  },
  questions: [] as Question[],
  papers: [] as { id: string; classId: string; name: string; subject: string; date: number; ids: string[] }[],
  records: [] as ExamRecord[],
  notices: [] as Notice[],
})
