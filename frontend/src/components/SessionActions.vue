<template>
  <span v-if="message" role="status">{{ message }}</span>
  <button class="btn btn-sm" :disabled="busy" @click="renew">续期</button>
  <button class="btn btn-sm" :disabled="busy" @click="logout">退出</button>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { type TokenScope, clearToken, eduApi, getTokenByScope, setToken, systemApi } from '@/api'

const { scope } = defineProps<{ scope: TokenScope }>()
const router = useRouter()
const busy = ref(false)
const message = ref('')
const session = {
  admin: { refresh: systemApi.adminRefresh, logout: systemApi.adminLogout, login: '/admin/login' },
  teacher: { refresh: eduApi.teacherRefresh, logout: eduApi.teacherLogout, login: '/teacher/login' },
  student: { refresh: eduApi.studentRefresh, logout: eduApi.studentLogout, login: '/student/index' },
}[scope]

async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  message.value = ''
  try {
    await action()
  } catch (error) {
    message.value = error instanceof Error ? error.message : '会话操作失败'
  } finally {
    busy.value = false
  }
}

const renew = () => run(async () => {
  const previous = getTokenByScope(scope)
  const result = await session.refresh()
  const token = 'accessToken' in result ? result.accessToken : result.token
  if (!token) throw new Error('续期失败，请重新登录')
  if (getTokenByScope(scope) === previous) {
    setToken(token, scope)
    message.value = '已续期'
  }
})

const logout = () => run(async () => {
  await session.logout()
  clearToken(scope)
  await router.replace(session.login)
})
</script>
