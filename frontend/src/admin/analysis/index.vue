<template>
  <div id="app"></div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { runProtoPage } from '@/utils/protoRuntime'
import pageJs from './page.js?raw'
import js0 from './common.js?raw'

defineOptions({ name: 'ProtoAdmin_Analysis' })

onMounted(() => {
  runProtoPage(String(js0), '')
  runProtoPage('', String(pageJs))
})
</script>


