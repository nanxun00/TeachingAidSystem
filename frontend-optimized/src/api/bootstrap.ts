import { adminStore, studentStore, teacherStore } from '@/stores/demoData'
import { bootstrap } from './edu'

const parseJson = (value: any, fallback: any) => {
  if (!value) return fallback
  if (Array.isArray(value) || typeof value === 'object') return value
  try { return JSON.parse(value) } catch { return fallback }
}

const asArray = (value: any) => Array.isArray(value) ? value : []

const questionType = (type?: string) => {
  const map: Record<string, string> = { single: '单选题', multi: '多选题', blank: '填空题', judge: '判断题' }
  return map[type || ''] || type || ''
}
const difficultyName = (value?: string) => {
  const map: Record<string, string> = { easy: '简单', medium: '中等', hard: '困难' }
  return map[value || ''] || value || ''
}

/** 后端返回的教学数据映射到前端三个 store；失败时清空教学数据，避免展示本地演示内容 */
export async function connectBackend(): Promise<boolean> {
  try {
    const d: any = await bootstrap()
    if (!d || typeof d !== 'object') return false

    if (d.classes) {
      teacherStore.classes = asArray(d.classes).map((c: any) => ({
        ...c,
        desc: c.classDesc ?? c.class_desc ?? c.description ?? '',
        createdAt: c.createdAt ?? c.created_at ?? 0,
        students: asArray(d.students)
          .filter((s: any) => (s.classId ?? s.class_id) === c.id)
          .map((s: any) => ({ id: s.id, name: s.name, no: s.no, email: s.email })),
      })) as any
    }

    if (d.courses) teacherStore.courses = asArray(d.courses).map((c: any) => ({ id: c.id, classId: c.class_id ?? c.classId, name: c.name })) as any
    if (d.chapters) teacherStore.chapters = asArray(d.chapters).map((c: any) => ({ id: c.id, classId: c.class_id ?? c.classId, course: c.course, name: c.name })) as any
    if (d.cats) teacherStore.cats = asArray(d.cats).map((c: any) => ({ id: c.id, classId: c.class_id ?? c.classId, chapter: c.chapter, name: c.name })) as any
    if (d.mats) teacherStore.materials = asArray(d.mats).map((m: any) => ({
      ...m,
      date: Number(m.date) || 0,
      video: m.video || m.fileUrl || m.file_url || undefined,
      coverUrl: m.coverUrl || m.cover_url || undefined,
      dur: m.dur || undefined,
      durationSec: Number(m.durationSec ?? m.duration_sec) || 0,
    })) as any

    if (d.questions) {
      teacherStore.questions = asArray(d.questions).map((q: any) => ({
        ...q,
        type: questionType(q.type),
        difficulty: difficultyName(q.difficulty),
        options: parseJson(q.options, []),
        point: q.point || '',
      })) as any
    }
    if (d.papers) {
      teacherStore.papers = asArray(d.papers).map((p: any) => ({
        ...p,
        classId: p.class_id ?? p.classId,
        date: Number(p.date) || 0,
        ids: parseJson(p.ids, []),
      })) as any
    }
    if (d.records) {
      teacherStore.records = asArray(d.records).map((r: any) => ({
        ...r,
        studentId: r.student_id ?? r.studentId,
        studentName: r.student_name ?? r.studentName ?? '',
        paperId: r.paper_id ?? r.paperId,
        paperName: r.paper_name ?? r.paperName ?? '',
        ts: r.ts ?? r.created_at ?? r.createTime ?? 0,
        items: parseJson(r.items, []),
      })) as any
    }
    if (d.notices) {
      teacherStore.notices = asArray(d.notices) as any
      adminStore.notices = asArray(d.notices) as any
      studentStore.notices = asArray(d.notices) as any
    }

    if (d.courses) {
      studentStore.kb.courses = asArray(d.courses).map((c: any) => ({ id: c.id, classId: c.class_id ?? c.classId, name: c.name })) as any
    }
    if (d.chapters) {
      studentStore.kb.chapters = asArray(d.chapters).map((c: any) => ({ id: c.id, course: c.course, name: c.name })) as any
    }
    if (d.cats) {
      studentStore.kb.cats = asArray(d.cats).map((c: any) => ({ id: c.id, chapter: c.chapter, name: c.name })) as any
    }
    if (d.mats) {
      studentStore.kb.mats = asArray(d.mats).map((m: any) => ({
        id: m.id,
        classId: m.classId ?? m.class_id,
        cat: m.cat,
        type: m.type,
        name: m.name,
        size: m.size || `${Math.round((m.fileSize ?? m.file_size ?? 0) / 1024)} KB`,
        date: Number(m.date) || 0,
        content: m.content || '',
        video: m.video || m.fileUrl || m.file_url || undefined,
        coverUrl: m.coverUrl || m.cover_url || undefined,
        dur: m.dur || undefined,
        durationSec: Number(m.durationSec ?? m.duration_sec) || 0,
      })) as any
    }
    if (d.questions) studentStore.questions = [...teacherStore.questions] as any
    if (d.papers) studentStore.papers = [...teacherStore.papers] as any
    if (d.records) studentStore.records = [...teacherStore.records] as any

    const profile = d.profile
    if (profile) {
      const name = profile.nickname || profile.name
      if (name && profile.role !== 'admin') {
        teacherStore.currentUser.name = name
        studentStore.currentUser.name = name
      }
      if (profile.role === 'student') {
        studentStore.currentUser.id = profile.studentId || ''
        studentStore.currentUser.classId = profile.classId || ''
      }
      // bootstrap 的 profile 只含 role/teacherId/studentId/classId，不含姓名；
      // 若上面没取到 name，补一次 /edu/profile 拉取真实姓名（教师/学生端标题与头像依赖它）
      if (!name) {
        void import('./edu').then(({ eduProfile }) =>
          eduProfile().then((p: any) => {
            const realName = p?.name || p?.nickname || ''
            if (realName) {
              teacherStore.currentUser.name = realName
              studentStore.currentUser.name = realName
            }
          }).catch(() => {})
        )
      }
    }
    return true
  } catch {
    teacherStore.classes = []
    teacherStore.courses = []
    teacherStore.chapters = []
    teacherStore.cats = []
    teacherStore.materials = []
    teacherStore.questions = []
    teacherStore.papers = []
    teacherStore.records = []
    teacherStore.notices = []
    studentStore.kb.courses = []
    studentStore.kb.chapters = []
    studentStore.kb.cats = []
    studentStore.kb.mats = []
    studentStore.questions = []
    studentStore.papers = []
    studentStore.records = []
    studentStore.notices = []
    adminStore.notices = []
    return false
  }
}
