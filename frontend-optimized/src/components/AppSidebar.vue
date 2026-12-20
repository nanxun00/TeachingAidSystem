<template>
  <aside class="app-sidebar" :class="{ 'sb-hidden': sidebarCollapsed }">
    <div class="sb-brand">
      <span class="sb-mark">教</span>
      <span class="sb-brand-txt">
        <b>教学辅助系统</b>
      </span>
    </div>

    <nav class="sb-nav">
      <div v-for="(g, gi) in sections" :key="gi" class="sb-group">
        <div v-if="g.title" class="sb-group-title">{{ g.title }}</div>
        <a
          v-for="it in g.items"
          :key="it.path"
          class="sb-item"
          :class="{ active: route.path === it.path }"
          @click="go(it.path)"
        >
          <span class="sb-ico" :class="'tone-' + (it.tone || 'purple')">
            <SvgIcon :name="it.icon" :size="17" />
          </span>
          <span class="sb-label">{{ it.name }}</span>
        </a>
      </div>
    </nav>

    <div class="sb-foot">
      <button v-if="showLogout" class="sb-logout-btn" @click="$emit('logout')">
        <SvgIcon name="logout" :size="17" />
        <span>退出登录</span>
      </button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { sidebarCollapsed } from '@/stores/sidebar'

interface SidebarItem {
  name: string
  path: string
  icon: string
  tone?: 'purple' | 'blue' | 'cyan' | 'orange' | 'green' | 'red' | 'gray' | 'slate'
}
interface SidebarSection {
  title?: string
  items: SidebarItem[]
}

defineProps<{
  brand: string
  sections: SidebarSection[]
  user?: { name: string; email?: string; role?: string }
  showLogout?: boolean
}>()
defineEmits<{ logout: [] }>()
// user 仅保留类型兼容：当前底部改为整行退出按钮，用户信息显示在顶部栏

const route = useRoute()
const router = useRouter()
const go = (path: string) => {
  if (path !== route.path) void router.push(path)
}
</script>

<style scoped>
.app-sidebar {
  --sb-w: 232px;
  position: fixed;
  inset: 0 auto 0 0;
  width: var(--sb-w);
  z-index: 60;
  display: flex;
  flex-direction: column;
  background: linear-gradient(175deg, #6d28d9 0%, #5b21b6 55%, #4c1d95 100%);
  border-right: 1px solid rgba(255,255,255,.08);
  transition: transform .2s ease;
}
.app-sidebar.sb-hidden { transform: translateX(-100%); }

.sb-brand {
  position: relative;
  height: 68px;
  flex: 0 0 68px;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 0 16px;
  overflow: hidden;
  border-bottom: 1px solid rgba(255,255,255,.14);
}
/* 校园建筑剪影：淡紫叠底 + 实景图，和登录页同源 */
.sb-brand::before {
  content: '';
  position: absolute;
  inset: 0;
  background: url('/login-campus.jpg') center 42% / cover no-repeat;
  opacity: .14;
  filter: grayscale(1);
}
.sb-brand::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(115deg, rgba(76,29,149,.42), rgba(91,33,182,.28));
}
.sb-mark {
  position: relative;
  z-index: 1;
  width: 34px;
  height: 34px;
  flex: 0 0 34px;
  border-radius: 9px;
  background: rgba(255,255,255,.96);
  color: #6d28d9;
  display: grid;
  place-items: center;
  font-size: 17px;
  font-weight: 700;
  box-shadow: 0 2px 8px rgba(76,29,149,.35);
}
.sb-brand-txt { position: relative; z-index: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.3; }
.sb-brand-txt b { font-size: 14.5px; font-weight: 700; color: #fff; white-space: nowrap; text-shadow: 0 1px 3px rgba(76,29,149,.35); }

.sb-nav {
  flex: 1;
  overflow-y: auto;
  padding: 10px 0 16px;
}
.sb-group + .sb-group { margin-top: 6px; }
.sb-group-title {
  padding: 12px 20px 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: .06em;
  color: rgba(255,255,255,.48);
}
.sb-item {
  display: flex;
  align-items: center;
  gap: 11px;
  min-height: 42px;
  margin: 1px 10px;
  padding: 6px 13px;
  border-radius: 6px;
  color: rgba(255,255,255,.82);
  font-size: 13.5px;
  cursor: pointer;
  transition: background .15s, color .15s;
}
.sb-item:hover { background: rgba(255,255,255,.12); color: #fff; }
.sb-item.active {
  background: rgba(255,255,255,.2);
  color: #fff;
  font-weight: 600;
}
.sb-ico {
  width: 26px;
  height: 26px;
  flex: 0 0 26px;
  border-radius: 7px;
  display: grid;
  place-items: center;
}
.sb-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* 紫底上的图标：统一半透明白底 + 白色线性图标 */
.sb-ico { background: rgba(255,255,255,.16); color: #fff; }
.sb-item.active .sb-ico { background: rgba(255,255,255,.28); color: #fff; }

.sb-foot {
  flex: 0 0 auto;
  padding: 12px 14px;
  border-top: 1px solid rgba(255,255,255,.14);
}
/* 整行退出按钮：紫底半透明，参考健康管理系统底部退出键 */
.sb-logout-btn {
  width: 100%;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: 1px solid rgba(255,255,255,.32);
  border-radius: 9px;
  background: rgba(255,255,255,.12);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background .15s, color .15s, border-color .15s;
}
.sb-logout-btn:hover { background: #fff; color: #6d28d9; border-color: #fff; }
.sb-logout-btn:active { background: #ede9fe; }

@media (max-width: 900px) {
  .app-sidebar { display: none; }
}
</style>
