import { get, post, put, patch, del, upload, request, getBlob } from './request'

type AnyObj = Record<string, any>

/* 教师/学生登录 */
export const teacherCaptcha = () => get<AnyObj>('/edu/auth/captcha')
export const teacherLogin = (body: AnyObj) => post<AnyObj>('/edu/auth/login', body)
export const teacherRefresh = () => post<AnyObj>('/edu/auth/refresh')
export const teacherLogout = () => post<void>('/edu/auth/logout')

export const studentCaptcha = () => get<AnyObj>('/edu/student/auth/captcha')
export const studentEmailCode = (email: string) => post<AnyObj>('/edu/student/auth/email-code', { email })
export const studentLogin = (body: AnyObj) => post<AnyObj>('/edu/student/auth/login', body)
export const studentRegister = (body: AnyObj) => post<AnyObj>('/edu/student/auth/register', body)
export const studentRefresh = () => post<AnyObj>('/edu/student/auth/refresh')
export const studentLogout = () => post<void>('/edu/student/auth/logout')

/* 师生个人资料 */
export const eduProfile = () => get<AnyObj>('/edu/profile')
export const updateEduProfile = (body: AnyObj) => patch<AnyObj>('/edu/profile', body)

/* 全量数据 */
export const bootstrap = (scope?: string) => get<AnyObj>('/edu/bootstrap', { scope })

/* 知识库 */
export const listCourses = (classId?: string) => get<any[]>('/edu/courses', { classId })
export const addCourse = (body: AnyObj) => post<AnyObj>('/edu/courses', body)
export const updateCourse = (id: string, body: AnyObj) => put<AnyObj>(`/edu/courses/${id}`, body)
export const deleteCourse = (id: string) => del<void>(`/edu/courses/${id}`)

export const listChapters = (classId?: string, course?: string) => get<any[]>('/edu/chapters', { classId, course })
export const addChapter = (body: AnyObj) => post<AnyObj>('/edu/chapters', body)
export const updateChapter = (id: string, body: AnyObj) => put<AnyObj>(`/edu/chapters/${id}`, body)
export const deleteChapter = (id: string) => del<void>(`/edu/chapters/${id}`)

export const listPoints = (classId?: string, chapter?: string) => get<any[]>('/edu/points', { classId, chapter })
export const addPoint = (body: AnyObj) => post<AnyObj>('/edu/points', body)
export const updatePoint = (id: string, body: AnyObj) => put<AnyObj>(`/edu/points/${id}`, body)
export const deletePoint = (id: string) => del<void>(`/edu/points/${id}`)

export const listMaterials = (params: AnyObj) => get<any[]>('/edu/materials', params)
export const getMaterial = (id: string) => get<AnyObj>(`/edu/materials/${id}`)
export const addMaterial = (body: AnyObj) => post<AnyObj>('/edu/materials', body)
export const updateMaterial = (id: string, body: AnyObj) => put<AnyObj>(`/edu/materials/${id}`, body)
export const deleteMaterial = (id: string) => del<void>(`/edu/materials/${id}`)
export const aiUploadMaterial = (classId: string, cat: string, content?: string) => post<AnyObj>('/edu/materials/ai-upload', { classId, cat, content })
export const uploadMaterialFile = (file: File, materialId: string) => upload<AnyObj>(`/edu/materials/${materialId}/file`, file)
export const getMaterialFile = (materialId: string) => getBlob(`/edu/materials/${materialId}/file`)

export const syncClasses = (classes: any[]) => put<void>('/edu/sync/classes', classes)
export const syncKb = (body: AnyObj) => put<void>('/edu/sync/kb', body)

/* 题库与试卷 */
export const listQuestions = (params: AnyObj) => get<AnyObj>('/edu/questions', params)
export const getQuestion = (id: string) => get<AnyObj>(`/edu/questions/${id}`)
export const addQuestion = (body: AnyObj) => post<AnyObj>('/edu/questions', body)
export const batchAddQuestions = (body: AnyObj) => post<AnyObj>('/edu/questions/batch', body)
export const updateQuestion = (id: string, body: AnyObj) => put<AnyObj>(`/edu/questions/${id}`, body)
export const deleteQuestion = (id: string) => del<void>(`/edu/questions/${id}`)

export const listPapers = (params: AnyObj) => get<AnyObj>('/edu/papers', params)
export const getPaper = (id: string) => get<AnyObj>(`/edu/papers/${id}`)
export const paperSummary = (id: string) => get<AnyObj>(`/edu/papers/${id}/summary`)
export const addPaper = (body: AnyObj) => post<AnyObj>('/edu/papers', body)
export const updatePaper = (id: string, body: AnyObj) => put<AnyObj>(`/edu/papers/${id}`, body)
export const deletePaper = (id: string) => del<void>(`/edu/papers/${id}`)
export const parsePaper = (classId: string, text: string) => post<AnyObj>(`/edu/paper/parse?classId=${encodeURIComponent(classId)}&text=${encodeURIComponent(text)}`)
export const generatePaper = (body: AnyObj) => post<AnyObj>('/edu/paper/generate', body)

export const syncQuestions = (body: AnyObj) => put<void>('/edu/sync/questions', body)
export const syncPapers = (body: AnyObj) => put<void>('/edu/sync/papers', body)
export const syncRecords = (body: AnyObj) => put<void>('/edu/sync/records', body)

/* 班级与学生 */
export const listClasses = () => get<any[]>('/edu/classes')
export const addClass = (body: AnyObj) => post<AnyObj>('/edu/classes', body)
export const updateClass = (id: string, body: AnyObj) => put<AnyObj>(`/edu/classes/${id}`, body)
export const deleteClass = (id: string) => del<void>(`/edu/classes/${id}`)
export const listStudents = (classId?: string, kw?: string) => get<AnyObj>('/edu/students', { classId, kw })
export const lookupStudents = (name: string, email: string) => get<AnyObj>('/edu/students/lookup', { name, email })
export const attachStudent = (body: AnyObj) => post<AnyObj>('/edu/students/attach', body)
export const addStudent = (body: AnyObj) => post<AnyObj>('/edu/students', body)
export const batchAddStudents = (body: AnyObj) => post<AnyObj>('/edu/students/batch', body)
export const updateStudent = (id: string, body: AnyObj) => put<AnyObj>(`/edu/students/${id}`, body)
export const deleteStudent = (id: string) => del<void>(`/edu/students/${id}`)
export const classStats = (params: AnyObj) => get<AnyObj>('/edu/stats/summary', params)
export const syncStudents = (body?: AnyObj) => post<AnyObj>('/edu/sync/students', body)
/** 兼容旧调用名；语义已改为复制独立副本，不再是班级共享发布 */
export const publishStudents = syncStudents

/* 工作台、公告 */
export const workbenchStats = () => get<AnyObj>('/edu/stats/workbench')
export const listNotices = (scope?: string) => get<any[]>('/edu/notices', { scope })
export const adminNotices = (params: AnyObj) => get<any[]>('/edu/admin/notices', params)
export const addNotice = (body: AnyObj) => post<AnyObj>('/edu/admin/notices', body)
export const updateNotice = (id: string, body: AnyObj) => put<AnyObj>(`/edu/admin/notices/${id}`, body)
export const deleteNotice = (id: string) => del<void>(`/edu/admin/notices/${id}`)
export const publishNotice = (id: string, status: string) => request<AnyObj>('PUT', `/edu/admin/notices/${id}/publish`, { params: { status } })

/* 考试与分析 */
export const submitExam = (body: AnyObj, idempotencyKey?: string) => request<AnyObj>('POST', '/edu/exam/submit', {
  body,
  headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
})
export const examResult = (recordId: string) => get<AnyObj>('/edu/exam/result', { recordId })
export const listRecords = (params: AnyObj) => get<AnyObj>('/edu/records', params)
export const deleteRecord = (id: string) => del<void>(`/edu/records/${id}`)
export const aiAnalysis = (body: AnyObj) => post<AnyObj>('/edu/ai/analysis', body)
export const fetchGraph = (params: AnyObj) => get<AnyObj>('/edu/graph', params)
export const generateGraph = (body: AnyObj) => post<AnyObj>('/edu/graph/generate', body)

export const pdfAnalysis = (id: string) => getBlob('/edu/pdf/analysis', { id })
export const pdfResult = (id: string) => getBlob('/edu/pdf/result', { id })
export const pdfPaper = (id: string) => getBlob('/edu/pdf/paper', { id })
