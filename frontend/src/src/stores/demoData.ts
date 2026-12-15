import { reactive } from 'vue'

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
const ago = (days: number, hour = 10) => Date.now() - days * 86400000 - hour * 3600000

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

export const adminStore = reactive({
  currentUser: {
    username: 'admin', nickname: '系统管理员', phone: '13800000001',
    email: 'admin@edu.cn', dept: '信息化中心', role: '超级管理员', createTime: '2024-01-08',
  },
  users: [
    { id: 'u1', username: 'admin', nickname: '系统管理员', gender: '男', status: '正常', category: '管理员', roles: ['超级管理员'], phone: '13800000001', email: 'admin@edu.cn', description: '系统最高管理员', createTime: ago(600) },
    { id: 'u2', username: 'teacher', nickname: '张明', gender: '男', status: '正常', category: '教师', roles: ['教师'], phone: '13800000002', email: 'teacher@edu.cn', description: '计算机学院教师', createTime: ago(500) },
    { id: 'u3', username: 'lihua', nickname: '李华', gender: '女', status: '正常', category: '学生', roles: ['学生'], phone: '13800000003', email: 'lihua@stu.edu.cn', description: '软件工程 2201 班', createTime: ago(420) },
    { id: 'u4', username: 'wangqiang', nickname: '王强', gender: '男', status: '正常', category: '学生', roles: ['学生'], phone: '13800000004', email: 'wangqiang@stu.edu.cn', description: '软件工程 2201 班', createTime: ago(410) },
    { id: 'u5', username: 'zhaomin', nickname: '赵敏', gender: '女', status: '正常', category: '教师', roles: ['教师'], phone: '13800000005', email: 'zhaomin@edu.cn', description: '数学学院教师', createTime: ago(380) },
    { id: 'u6', username: 'guest01', nickname: '访客用户', gender: '女', status: '停用', category: '访客', roles: ['访客'], phone: '13800000006', email: 'guest@edu.cn', description: '临时访客账号', createTime: ago(120) },
    { id: 'u7', username: 'sunli', nickname: '孙丽', gender: '女', status: '正常', category: '学生', roles: ['学生'], phone: '13800000007', email: 'sunli@stu.edu.cn', description: '数据科学 2202 班', createTime: ago(300) },
    { id: 'u8', username: 'zhou Tao', nickname: '周涛', gender: '男', status: '正常', category: '教师', roles: ['教师'], phone: '13800000008', email: 'zhoutao@edu.cn', description: '网络中心教师', createTime: ago(260) },
  ] as User[],
  roles: [
    { id: 'r1', name: '超级管理员', code: 'super_admin', sort: 1, status: '正常', dataScope: 1, description: '拥有全部权限', sys: true, perms: ['admin:*', 'teacher:*', 'student:*'] },
    { id: 'r2', name: '教师', code: 'teacher', sort: 2, status: '正常', dataScope: 2, description: '班级与教学管理', sys: true, perms: ['teacher:index', 'teacher:classes', 'teacher:knowledge', 'teacher:question-bank'] },
    { id: 'r3', name: '学生', code: 'student', sort: 3, status: '正常', dataScope: 5, description: '学习与测试', sys: true, perms: ['student:index', 'student:knowledge', 'student:test'] },
    { id: 'r4', name: '教务管理员', code: 'edu_admin', sort: 4, status: '正常', dataScope: 1, description: '教学数据维护', sys: false, perms: ['admin:user', 'admin:role', 'admin:notice'] },
    { id: 'r5', name: '访客', code: 'guest', sort: 5, status: '停用', dataScope: 5, description: '只读访问', sys: false, perms: [] },
  ] as Role[],
  notices: [
    { id: 'n1', title: '2026 年春季学期教学系统上线通知', type: '公告', createUserString: '系统管理员', noticeScope: '全部', noticeMethods: ['站内信', '弹窗'], status: '已发布', isTiming: '否', publishTime: ago(2), content: '各位师生：新的教学辅助系统已正式上线，支持知识库、题库、智能组卷与学情分析等功能，欢迎使用。' },
    { id: 'n2', title: '关于期中考试安排的通知', type: '通知', createUserString: '张明', noticeScope: '教师', noticeMethods: ['站内信'], status: '已发布', isTiming: '否', publishTime: ago(5), content: '期中考试将于第 10 周进行，请各位教师提前完成试卷命制与发布。' },
    { id: 'n3', title: '知识库资料规范要求', type: '公告', createUserString: '系统管理员', noticeScope: '全部', noticeMethods: ['站内信'], status: '已发布', isTiming: '否', publishTime: ago(9), content: '上传资料请按课程-章节-知识点三级目录归类，视频时长建议控制在 20 分钟以内。' },
    { id: 'n4', title: '系统维护公告（定时发布）', type: '通知', createUserString: '系统管理员', noticeScope: '全部', noticeMethods: ['站内信', '弹窗'], status: '待发布', isTiming: '是', publishTime: Date.now() + 86400000, content: '本周日凌晨 2:00-4:00 系统进行维护升级，届时服务暂不可用。' },
    { id: 'n5', title: '学生账号注册开放通知', type: '公告', createUserString: '系统管理员', noticeScope: '学生', noticeMethods: ['站内信'], status: '已发布', isTiming: '否', publishTime: ago(15), content: '学生账号注册功能已开放，请使用学校邮箱完成注册。' },
  ] as Notice[],
  loginLogs: [
    { id: 'l1', user: 'admin', action: '登录成功', status: '成功', ip: '192.168.1.10', place: '广东 深圳', browser: 'Chrome 126', os: 'Windows 11', ts: ago(0, 1) },
    { id: 'l2', user: 'teacher', action: '登录成功', status: '成功', ip: '192.168.1.23', place: '广东 深圳', browser: 'Edge 126', os: 'Windows 10', ts: ago(0, 3) },
    { id: 'l3', user: 'lihua', action: '密码错误', status: '失败', ip: '10.0.0.15', place: '北京 海淀', browser: 'Chrome 125', os: 'Windows 11', ts: ago(1, 2) },
    { id: 'l4', user: 'admin', action: '登录成功', status: '成功', ip: '192.168.1.10', place: '广东 深圳', browser: 'Chrome 126', os: 'Windows 11', ts: ago(1, 6) },
    { id: 'l5', user: 'guest01', action: '账号停用', status: '失败', ip: '172.16.0.8', place: '上海 浦东', browser: 'Firefox 127', os: 'macOS 14', ts: ago(2, 4) },
  ] as LogItem[],
  opLogs: [
    { id: 'o1', user: 'admin', action: '修改配置', status: '成功', ip: '192.168.1.10', place: '广东 深圳', browser: 'Chrome 126', os: 'Windows 11', module: '系统配置', content: '修改网站基础配置', cost: 86, ts: ago(0, 2) },
    { id: 'o2', user: '张明', action: '发布试卷', status: '成功', ip: '192.168.1.23', place: '广东 深圳', browser: 'Edge 126', os: 'Windows 10', module: '题库试卷', content: '发布《数据结构》期中测试卷到学生端', cost: 142, ts: ago(1, 5) },
    { id: 'o3', user: 'admin', action: '删除用户', status: '失败', ip: '192.168.1.10', place: '广东 深圳', browser: 'Chrome 126', os: 'Windows 11', module: '用户管理', content: '尝试删除内置管理员账号', cost: 12, ts: ago(2, 3) },
    { id: 'o4', user: '赵敏', action: '上传资料', status: '成功', ip: '192.168.1.31', place: '广东 深圳', browser: 'Chrome 125', os: 'Windows 11', module: '知识库', content: '上传《概率论》第 3 章课件', cost: 231, ts: ago(3, 4) },
  ] as LogItem[],
  messages: [
    { id: 'm1', title: '您有 3 条新的学生测试记录待查看', type: '业务', status: '未读', content: '教师端已同步最新测试记录，请及时查看班级学情。', ts: ago(0, 2) },
    { id: 'm2', title: '系统配置已更新', type: '系统', status: '已读', content: '登录安全策略已更新，请留意。', ts: ago(1, 4) },
    { id: 'm3', title: '新用户注册提醒', type: '业务', status: '未读', content: '学生 孙丽 完成了账号注册。', ts: ago(2, 6) },
    { id: 'm4', title: '每周数据报表已生成', type: '系统', status: '已读', content: '本周活跃用户与访问统计报表已生成。', ts: ago(4, 8) },
  ] as Message[],
  config: {
    siteName: '教学辅助系统', siteDesc: '集知识库、题库、智能组卷与学情分析于一体的教学平台',
    copyright: '© 2026 教学辅助系统', icp: '粤ICP备2026000001号',
    passwordErrorLockThreshold: 5, passwordErrorLockTime: 30, captchaEnabled: true,
    mailProtocol: 'SMTP', mailHost: 'smtp.edu.cn', mailPort: 465, mailFrom: 'noreply@edu.cn',
    smsSupplier: '阿里云', smsAccessKey: 'LTAI********', smsSignName: '教学辅助',
    storageType: '本地', storagePath: '/data/upload', maxFileSize: 50,
    clientVersion: '1.2.0', clientAutoUpdate: true,
  } as Record<string, string | number | boolean>,
  files: [
    { id: 'f1', name: '数据结构-第1章-绪论.pdf', type: '课件', size: '2.4 MB', owner: 'teacher', category: '教师', updated: ago(3) },
    { id: 'f2', name: '计算机网络-第3章-传输层.pptx', type: '课件', size: '5.1 MB', owner: 'zhoutao', category: '教师', updated: ago(6) },
    { id: 'f3', name: '概率论-知识点总结.docx', type: '文档', size: '860 KB', owner: 'zhaomin', category: '教师', updated: ago(9) },
    { id: 'f4', name: '李华的错题集.pdf', type: '试卷', size: '1.2 MB', owner: 'lihua', category: '学生', updated: ago(1) },
    { id: 'f5', name: '系统操作手册.pdf', type: '文档', size: '3.3 MB', owner: 'admin', category: '管理员', updated: ago(20) },
  ],
})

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

const makeStudents = (prefix: string, n: number): Student[] =>
  Array.from({ length: n }, (_, i) => ({
    id: `${prefix}-s${i + 1}`,
    name: ['李华', '王强', '孙丽', '陈晨', '刘洋', '周杰', '吴芳', '郑浩'][i % 8],
    no: `2022${prefix}${String(i + 1).padStart(3, '0')}`,
    email: `stu${prefix}${i + 1}@edu.cn`,
  }))

export const teacherStore = reactive({
  currentUser: { name: '张明', username: 'teacher', role: '教师', loginTime: fmtTime(Date.now() - 3600000) },
  classes: [
    { id: 'c1', name: '软件工程 2201 班', desc: '大二 · 计算机学院', createdAt: ago(400), students: makeStudents('c1', 8) },
    { id: 'c2', name: '数据科学 2202 班', desc: '大二 · 数学学院', createdAt: ago(360), students: makeStudents('c2', 6) },
    { id: 'c3', name: '网络工程 2301 班', desc: '大一 · 计算机学院', createdAt: ago(200), students: makeStudents('c3', 7) },
  ] as ClassInfo[],
  courses: [
    { id: 'k-c1', classId: 'c1', name: '数据结构' },
    { id: 'k-c2', classId: 'c1', name: '计算机网络' },
    { id: 'k-c3', classId: 'c2', name: '概率论与数理统计' },
  ],
  chapters: [
    { id: 'k-ch1', classId: 'c1', course: '数据结构', name: '第一章 绪论' },
    { id: 'k-ch2', classId: 'c1', course: '数据结构', name: '第二章 线性表' },
    { id: 'k-ch3', classId: 'c1', course: '数据结构', name: '第三章 栈与队列' },
    { id: 'k-ch4', classId: 'c1', course: '计算机网络', name: '第三章 传输层' },
    { id: 'k-ch5', classId: 'c2', course: '概率论与数理统计', name: '第二章 随机变量' },
  ],
  cats: [
    { id: 'k-cat1', classId: 'c1', chapter: '第一章 绪论', name: '数据结构基本概念' },
    { id: 'k-cat2', classId: 'c1', chapter: '第二章 线性表', name: '顺序表与链表' },
    { id: 'k-cat3', classId: 'c1', chapter: '第三章 栈与队列', name: '栈的应用' },
    { id: 'k-cat4', classId: 'c1', chapter: '第三章 传输层', name: 'TCP 与 UDP' },
    { id: 'k-cat5', classId: 'c2', chapter: '第二章 随机变量', name: '常见分布' },
  ],
  materials: [
    { id: 'mat1', classId: 'c1', cat: '数据结构基本概念', type: 'outline', name: '数据结构教学大纲', size: '320 KB', date: ago(30), content: '本章介绍数据结构的基本概念、抽象数据类型与算法复杂度分析。' },
    { id: 'mat2', classId: 'c1', cat: '数据结构基本概念', type: 'slides', name: '第1章-绪论课件', size: '2.4 MB', date: ago(20), content: '数据结构绪论，包含数据元素、逻辑结构、存储结构等。' },
    { id: 'mat3', classId: 'c1', cat: '顺序表与链表', type: 'video', name: '链表的插入与删除演示', size: '18.6 MB', date: ago(15), content: '链表操作视频演示', video: 'https://example.com/v1' },
    { id: 'mat4', classId: 'c1', cat: '栈的应用', type: 'exam', name: '栈与队列习题集', size: '640 KB', date: ago(8), content: '栈与队列相关习题。' },
    { id: 'mat5', classId: 'c1', cat: 'TCP 与 UDP', type: 'slides', name: '传输层协议详解', size: '3.1 MB', date: ago(12), content: 'TCP 三次握手、四次挥手与拥塞控制。' },
  ] as Material[],
  questions: [
    { id: 'q1', paper: '数据结构期中考试卷', type: '单选题', point: '数据结构基本概念', difficulty: '简单', score: 5, stem: '数据结构是一门研究什么内容的学科？', options: ['数据元素之间的关系', '计算机硬件', '操作系统', '编程语言'], answer: 'A', analysis: '数据结构研究数据元素之间的逻辑关系与存储方式。' },
    { id: 'q2', paper: '数据结构期中考试卷', type: '单选题', point: '顺序表与链表', difficulty: '中等', score: 5, stem: '在单链表中删除结点 p 的后继结点，需要修改的指针是？', options: ['p->next', 'p->next->next', 'p', 'head'], answer: 'B', analysis: '令 p->next = p->next->next 即可删除后继。' },
    { id: 'q3', paper: '数据结构期中考试卷', type: '简答题', point: '栈的应用', difficulty: '中等', score: 10, stem: '简述栈在函数调用中的作用。', options: [], answer: '保存返回地址与局部变量', analysis: '函数调用栈用于保存现场。' },
    { id: 'q4', paper: '数据结构期末考试卷', type: '单选题', point: 'TCP 与 UDP', difficulty: '简单', score: 5, stem: 'TCP 协议属于 OSI 模型的哪一层？', options: ['网络层', '传输层', '应用层', '数据链路层'], answer: 'B', analysis: 'TCP 是传输层协议。' },
    { id: 'q5', paper: '数据结构期末考试卷', type: '判断题', point: '常见分布', difficulty: '简单', score: 5, stem: '正态分布是连续型随机变量分布。', options: ['正确', '错误'], answer: '正确', analysis: '正态分布为连续型分布。' },
  ] as Question[],
  papers: [
    { id: 'p1', classId: 'c1', name: '数据结构期中考试卷', subject: '数据结构', date: ago(14), ids: ['q1', 'q2', 'q3'] },
    { id: 'p2', classId: 'c1', name: '数据结构期末考试卷', subject: '数据结构', date: ago(60), ids: ['q4', 'q5'] },
  ],
  records: [
    { id: 'rec1', studentId: 'c1-s1', studentName: '李华', paperId: 'p1', paperName: '数据结构期中考试卷', ts: ago(2), score: 85, total: 100, accuracy: 85, duration: 42, items: [] },
    { id: 'rec2', studentId: 'c1-s2', studentName: '王强', paperId: 'p1', paperName: '数据结构期中考试卷', ts: ago(3), score: 72, total: 100, accuracy: 72, duration: 51, items: [] },
    { id: 'rec3', studentId: 'c1-s3', studentName: '孙丽', paperId: 'p1', paperName: '数据结构期中考试卷', ts: ago(4), score: 93, total: 100, accuracy: 93, duration: 38, items: [] },
    { id: 'rec4', studentId: 'c1-s4', studentName: '陈晨', paperId: 'p1', paperName: '数据结构期中考试卷', ts: ago(5), score: 66, total: 100, accuracy: 66, duration: 55, items: [] },
  ] as ExamRecord[],
  notices: adminStore.notices,
})

export const studentStore = reactive({
  currentUser: { name: '李华', email: 'lihua@stu.edu.cn', role: '学生', loginTime: fmtTime(Date.now() - 7200000) },
  kb: {
    courses: [
      { id: 'sk-c1', name: '数据结构' },
      { id: 'sk-c2', name: '计算机网络' },
      { id: 'sk-c3', name: '概率论与数理统计' },
    ],
    chapters: [
      { id: 'sk-ch1', course: '数据结构', name: '第一章 绪论' },
      { id: 'sk-ch2', course: '数据结构', name: '第二章 线性表' },
      { id: 'sk-ch3', course: '数据结构', name: '第三章 栈与队列' },
      { id: 'sk-ch4', course: '计算机网络', name: '第三章 传输层' },
      { id: 'sk-ch5', course: '概率论与数理统计', name: '第二章 随机变量' },
    ],
    cats: [
      { id: 'sk-cat1', chapter: '第一章 绪论', name: '数据结构基本概念' },
      { id: 'sk-cat2', chapter: '第二章 线性表', name: '顺序表与链表' },
      { id: 'sk-cat3', chapter: '第三章 栈与队列', name: '栈的应用' },
      { id: 'sk-cat4', chapter: '第三章 传输层', name: 'TCP 与 UDP' },
      { id: 'sk-cat5', chapter: '第二章 随机变量', name: '常见分布' },
    ],
    mats: [
      { id: 'sm1', cat: '数据结构基本概念', type: 'outline', name: '数据结构教学大纲', size: '320 KB', date: ago(30), content: '本章介绍数据结构的基本概念、抽象数据类型与算法复杂度分析。' },
      { id: 'sm2', cat: '数据结构基本概念', type: 'slides', name: '第1章-绪论课件', size: '2.4 MB', date: ago(20), content: '数据结构绪论，包含数据元素、逻辑结构、存储结构等。' },
      { id: 'sm3', cat: '顺序表与链表', type: 'video', name: '链表的插入与删除演示', size: '18.6 MB', date: ago(15), content: '链表操作视频演示' },
      { id: 'sm4', cat: '栈的应用', type: 'exam', name: '栈与队列习题集', size: '640 KB', date: ago(8), content: '栈与队列相关习题。' },
      { id: 'sm5', cat: 'TCP 与 UDP', type: 'slides', name: '传输层协议详解', size: '3.1 MB', date: ago(12), content: 'TCP 三次握手、四次挥手与拥塞控制。' },
      { id: 'sm6', cat: '常见分布', type: 'outline', name: '常见分布知识点梳理', size: '410 KB', date: ago(18), content: '二项分布、泊松分布、正态分布的性质与应用场景。' },
    ] as Material[],
  },
  questions: teacherStore.questions.map((q) => ({ ...q })),
  papers: teacherStore.papers.map((p) => ({ ...p })),
  records: [
    {
      id: 'sr1', studentId: 'c1-s1', studentName: '李华', paperId: 'p1', paperName: '数据结构期中考试卷',
      ts: ago(2), score: 85, total: 100, accuracy: 85, duration: 42,
      items: [
        { qid: 'q1', type: '单选题', point: '数据结构基本概念', correct: true, answer: 'A', score: 5 },
        { qid: 'q2', type: '单选题', point: '顺序表与链表', correct: false, answer: 'A', score: 0 },
        { qid: 'q3', type: '简答题', point: '栈的应用', correct: true, answer: '保存返回地址', score: 10 },
      ],
    },
    {
      id: 'sr2', studentId: 'c1-s1', studentName: '李华', paperId: 'p2', paperName: '数据结构期末考试卷',
      ts: ago(9), score: 72, total: 100, accuracy: 72, duration: 50,
      items: [
        { qid: 'q4', type: '单选题', point: 'TCP 与 UDP', correct: true, answer: 'B', score: 5 },
        { qid: 'q5', type: '判断题', point: '常见分布', correct: false, answer: '错误', score: 0 },
      ],
    },
  ] as ExamRecord[],
  notices: adminStore.notices,
})
