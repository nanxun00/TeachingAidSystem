<template>
  <AdminShell title="文件管理">
    <div class="page-head"><div><div class="page-title">文件管理</div><div class="page-sub">按账号检索其知识库资料与试题内容</div></div></div>

    <div class="card" style="margin-bottom:16px">
      <div class="card-body">
        <div class="chips">
          <span v-for="c in cats" :key="c" class="chip" :class="{ active: cat === c }" @click="pickCat(c)">{{ c }}</span>
        </div>
        <div class="row" style="margin-top:14px">
          <input v-model="keyword" class="input" style="max-width:320px" placeholder="输入昵称 / 用户名 / 邮箱搜索" @keyup.enter="doSearch" />
          <button class="btn btn-primary" @click="doSearch">搜索</button>
          <button class="btn" @click="keyword = ''; cat = '全部'">清空</button>
          <span class="spacer"></span>
          <span class="small muted">共 {{ results.length }} 个账号</span>
        </div>
      </div>
    </div>

    <div class="file-layout">
      <div class="card">
        <div class="card-head"><span class="card-title">账号列表</span></div>
        <div v-if="paged.length" class="card-body" style="padding:0">
          <div v-for="u in paged" :key="u.id" class="list-item" :class="{ active: selected?.id === u.id }" @click="selected = u">
            <div class="row" style="gap:8px"><span class="avatar" style="width:28px;height:28px;font-size:12px">{{ u.nickname.slice(0,1) }}</span><b>{{ u.nickname }}</b><span class="small muted">{{ u.username }}</span></div>
            <div class="small muted">{{ u.email }}</div>
          </div>
        </div>
        <div v-else class="empty">没有匹配的账号</div>
        <div class="pager" style="padding:12px 16px">
          <button class="btn btn-sm" :disabled="page <= 1" @click="page--">上一页</button>
          <span class="small">{{ page }} / {{ totalPages }}</span>
          <button class="btn btn-sm" :disabled="page >= totalPages" @click="page++">下一页</button>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div class="tabs" style="margin:0;border:none"><span class="tab" :class="{active:tab===0}" @click="tab=0">知识库</span><span class="tab" :class="{active:tab===1}" @click="tab=1">试题库</span></div>
          <span class="small muted" v-if="selected">{{ selected.nickname }} 的内容</span>
        </div>
        <div class="card-body">
          <template v-if="selected">
            <div v-if="tab === 0">
              <div v-for="m in materials" :key="m.id" class="row" style="justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--line)">
                <span><span class="tag tag-blue">{{ typeName(m.type) }}</span> <b>{{ m.name }}</b></span>
                <span class="small muted">{{ m.size }} · {{ fmtDate(m.date) }}</span>
              </div>
            </div>
            <div v-else>
              <div v-for="q in questions" :key="q.id" style="padding:10px 0;border-bottom:1px solid var(--line)">
                <div class="row"><span class="tag tag-purple">{{ q.type }}</span><b>{{ q.stem }}</b></div>
                <div class="small muted">{{ q.point }} · {{ q.difficulty }} · {{ q.score }} 分</div>
              </div>
            </div>
          </template>
          <div v-else class="empty"><div class="big">▣</div>请从左侧选择一个账号</div>
        </div>
      </div>
    </div>
  </AdminShell>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AdminShell from '@/components/AdminShell.vue'
import { adminStore, teacherStore, fmtDate, type User } from '@/stores/demoData'

const cats = ['全部', '管理员', '教师', '学生', '访客']
const cat = ref('全部')
const keyword = ref('')
const applied = ref('')
const page = ref(1)
const size = 4
const tab = ref(0)
const selected = ref<User | null>(null)

const results = computed(() => adminStore.users.filter((u) => {
  const okCat = cat.value === '全部' || u.category === cat.value
  const kw = applied.value.trim().toLowerCase()
  const okKw = !kw || u.nickname.toLowerCase().includes(kw) || u.username.toLowerCase().includes(kw) || u.email.toLowerCase().includes(kw)
  return okCat && okKw
}))
const totalPages = computed(() => Math.max(1, Math.ceil(results.value.length / size)))
const paged = computed(() => results.value.slice((page.value - 1) * size, page.value * size))
const doSearch = () => { applied.value = keyword.value; page.value = 1 }
const pickCat = (c: string) => { cat.value = c; page.value = 1 }
watch(results, (list) => { if (!list.length) selected.value = null; else if (!selected.value || !list.some((u) => u.id === selected.value?.id)) selected.value = list[0] }, { immediate: true })

const materials = computed(() => teacherStore.materials.filter((m) => m.classId === 'c1').slice(0, 6))
const questions = computed(() => teacherStore.questions.slice(0, 6))
const typeName = (t: string) => ({ outline: '大纲', slides: '课件', video: '视频', exam: '试卷' }[t] ?? t)
</script>

<style scoped>
.file-layout { display: grid; grid-template-columns: 340px 1fr; gap: 16px; align-items: start; }
@media (max-width: 900px) { .file-layout { grid-template-columns: 1fr; } }
</style>
