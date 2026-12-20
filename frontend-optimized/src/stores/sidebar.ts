import { ref } from 'vue'

// 三端共用的侧栏折叠状态；收起后主内容区左边距同步变为 0
export const sidebarCollapsed = ref(false)
export function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}
