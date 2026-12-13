<template>
  <AdminShell title="接口文档">
    <div class="page-head"><div><div class="page-title">前后端接口文档</div><div class="page-sub">后端权威、前端轻薄；全量同步与业务接口一览</div></div><span class="tag tag-green">v1.2</span></div>
    <div class="card" style="margin-bottom:16px">
      <div class="card-body">
        <div class="grid g4">
          <div class="stat"><div class="label">接口总数</div><div class="num">{{ total }}</div></div>
          <div class="stat"><div class="label">基础地址</div><div class="strong" style="margin-top:10px">/api</div></div>
          <div class="stat"><div class="label">鉴权方式</div><div class="strong" style="margin-top:10px">Bearer Token</div></div>
          <div class="stat"><div class="label">数据格式</div><div class="strong" style="margin-top:10px">application/json</div></div>
        </div>
      </div>
    </div>
    <div v-for="sec in sections" :key="sec.title" class="card" style="margin-bottom:14px">
      <div class="card-head"><span class="card-title">{{ sec.title }}</span><span class="small muted">{{ sec.rows.length }} 个接口</span></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th style="width:90px">方法</th><th style="width:280px">路径</th><th>说明</th></tr></thead>
          <tbody>
            <tr v-for="r in sec.rows" :key="r.path">
              <td><span class="tag" :class="methodClass(r.method)">{{ r.method }}</span></td>
              <td><code>{{ r.path }}</code></td>
              <td>{{ r.desc }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import AdminShell from '@/components/AdminShell.vue'

const sections = [
  { title: '一、通用约定', rows: [
    { method: 'GET', path: '/api/health', desc: '健康检查' },
    { method: 'POST', path: '/api/auth/login', desc: '账号密码登录' },
    { method: 'POST', path: '/api/auth/logout', desc: '退出登录' },
    { method: 'GET', path: '/api/auth/profile', desc: '获取当前用户信息' },
  ] },
  { title: '二、数据同步', rows: [
    { method: 'GET', path: '/edu/bootstrap', desc: '全量同步（知识库/题库/试卷/记录）' },
    { method: 'POST', path: '/edu/sync/push', desc: '增量推送本地变更' },
  ] },
  { title: '三、教师端接口', rows: [
    { method: 'GET', path: '/teacher/classes', desc: '班级与学生列表' },
    { method: 'POST', path: '/teacher/classes', desc: '新建/编辑班级' },
    { method: 'GET', path: '/teacher/knowledge', desc: '知识库三级结构' },
    { method: 'POST', path: '/teacher/knowledge/material', desc: '上传资料' },
    { method: 'GET', path: '/teacher/question-bank', desc: '题目与试卷' },
    { method: 'POST', path: '/teacher/question-bank/publish', desc: '发布到学生端' },
  ] },
  { title: '四、学生端接口', rows: [
    { method: 'GET', path: '/student/knowledge', desc: '学生知识库' },
    { method: 'GET', path: '/student/papers', desc: '可用试卷列表' },
    { method: 'POST', path: '/edu/paper/parse', desc: 'AI 解析试卷文本' },
    { method: 'POST', path: '/edu/exam/submit', desc: '提交答卷' },
    { method: 'GET', path: '/student/records', desc: '测试记录' },
    { method: 'GET', path: '/student/graph', desc: '知识图谱数据' },
  ] },
  { title: '五、AI 接口', rows: [
    { method: 'POST', path: '/edu/ai/analysis', desc: '学情分析报告生成' },
    { method: 'POST', path: '/edu/ai/paper-gen', desc: '智能组卷' },
    { method: 'POST', path: '/edu/ai/diagnose', desc: '薄弱知识点诊断' },
  ] },
  { title: '六、通知公告', rows: [
    { method: 'GET', path: '/notice/list', desc: '公告列表' },
    { method: 'POST', path: '/notice/publish', desc: '发布公告' },
    { method: 'DELETE', path: '/notice/{id}', desc: '删除公告' },
  ] },
  { title: '七、PDF 与导出', rows: [
    { method: 'POST', path: '/edu/pdf/report', desc: '生成学情报告 PDF' },
    { method: 'POST', path: '/edu/pdf/paper', desc: '生成试卷 PDF' },
  ] },
]
const total = sections.reduce((s, x) => s + x.rows.length, 0)
const methodClass = (m: string) => m === 'GET' ? 'tag-green' : m === 'POST' ? 'tag-blue' : 'tag-red'
</script>

<style scoped>
code { background: #f1f5f9; padding: 2px 6px; border-radius: 5px; font-size: 12px; color: #4338ca; }
</style>
