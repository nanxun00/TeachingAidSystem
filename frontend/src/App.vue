<template>
  <RouterView />
</template>

<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import { connectBackend } from '@/api/bootstrap'
import { connectAdmin } from '@/api/adminBootstrap'
import { getTokenByScope } from '@/api/request'

const route = useRoute()

const bootstrapByRoute = (path: string) => {
  if (path === '/admin/login' || path === '/teacher/login') return
  if (path.startsWith('/admin')) {
    if (getTokenByScope('admin')) void connectAdmin()
    return
  }
  if (path.startsWith('/teacher')) {
    if (getTokenByScope('teacher')) void connectBackend()
    return
  }
  if (path.startsWith('/student')) {
    if (getTokenByScope('student')) void connectBackend()
  }
}

onMounted(() => bootstrapByRoute(route.path))
watch(() => route.path, bootstrapByRoute)
</script>
