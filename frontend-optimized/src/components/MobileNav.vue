<template>
  <div class="mobile-nav">
    <button
      class="mobile-nav-btn"
      type="button"
      aria-label="打开导航菜单"
      :aria-expanded="open"
      @click="open = !open"
    >
      <span></span><span></span><span></span>
    </button>

    <Teleport to="body">
      <Transition name="mobile-menu">
        <div v-if="open" class="mobile-menu-mask" @click.self="open = false">
          <aside class="mobile-menu-panel">
          <div class="mobile-menu-head">
            <span class="mobile-menu-title">导航菜单</span>
            <button class="mobile-menu-close" type="button" aria-label="关闭导航菜单" @click="open = false">×</button>
          </div>

          <nav class="mobile-menu-nav">
            <section v-for="(group, index) in sections" :key="index" class="mobile-nav-group">
              <div v-if="group.title" class="mobile-nav-group-title">{{ group.title }}</div>
              <button
                v-for="item in group.items"
                :key="item.path"
                class="mobile-nav-item"
                :class="{ active: route.path === item.path }"
                type="button"
                @click="go(item.path)"
              >
                {{ item.name }}
              </button>
            </section>
          </nav>

            <div class="mobile-menu-foot">
              <button v-if="profilePath" class="mobile-menu-action" type="button" @click="go(profilePath)">个人中心</button>
              <button class="mobile-menu-action mobile-menu-logout" type="button" @click="logout">退出登录</button>
            </div>
          </aside>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

interface MobileNavItem {
  name: string
  path: string
}

interface MobileNavSection {
  title?: string
  items: MobileNavItem[]
}

const props = defineProps<{
  sections: MobileNavSection[]
  profilePath?: string
}>()

const emit = defineEmits<{
  (e: 'logout'): void
}>()

const route = useRoute()
const router = useRouter()
const open = ref(false)

const go = (path: string) => {
  open.value = false
  if (path !== route.path) {
    void router.push(path)
  }
}

const logout = () => {
  open.value = false
  emit('logout')
}
</script>

<style scoped>
.mobile-nav {
  display: none;
}

.mobile-nav-btn {
  width: 44px;
  height: 44px;
  flex: 0 0 44px;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--ink-2, #334155);
  cursor: pointer;
}

.mobile-nav-btn:active {
  background: #f1f5f9;
}

.mobile-nav-btn span {
  width: 20px;
  height: 2px;
  border-radius: 2px;
  background: currentColor;
}

.mobile-menu-mask {
  position: fixed;
  inset: 0;
  /* 必须高于页面内 position:fixed 的错误提示（z-index:200），否则退出按钮会被遮挡点不动 */
  z-index: 300;
  display: flex;
  align-items: flex-end;
  background: rgba(15, 23, 42, 0.46);
}

.mobile-menu-panel {
  width: 100%;
  max-height: 86vh;
  overflow-y: auto;
  padding: 14px 12px calc(14px + env(safe-area-inset-bottom));
  border-radius: 18px 18px 0 0;
  background: #fff;
  box-shadow: 0 -18px 50px rgba(15, 23, 42, 0.2);
}

.mobile-menu-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 44px;
  margin-bottom: 6px;
}

.mobile-menu-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--ink, #0f172a);
  overflow-wrap: anywhere;
}

.mobile-menu-close {
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 10px;
  background: #f1f5f9;
  color: #64748b;
  font-size: 24px;
  line-height: 1;
  cursor: pointer;
}

.mobile-menu-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.mobile-nav-group-title {
  padding: 12px 12px 5px;
  color: #94a3b8;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
}

.mobile-nav-item {
  width: 100%;
  min-height: 48px;
  padding: 10px 14px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: #334155;
  font-size: 14px;
  line-height: 1.45;
  text-align: left;
  overflow-wrap: anywhere;
  cursor: pointer;
}

.mobile-nav-item:active,
.mobile-nav-item.active {
  background: #f5f3ff;
  color: #7c3aed;
}

.mobile-menu-foot {
  display: flex;
  gap: 10px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid #e2e8f0;
}

.mobile-menu-action {
  flex: 1;
  min-height: 46px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #fff;
  color: #334155;
  font-size: 14px;
  cursor: pointer;
}

.mobile-menu-logout {
  border-color: #fee2e2;
  color: #dc2626;
}

.mobile-menu-enter-active,
.mobile-menu-leave-active {
  transition: opacity 0.18s ease;
}

.mobile-menu-enter-active .mobile-menu-panel,
.mobile-menu-leave-active .mobile-menu-panel {
  transition: transform 0.18s ease;
}

.mobile-menu-enter-from,
.mobile-menu-leave-to {
  opacity: 0;
}

.mobile-menu-enter-from .mobile-menu-panel,
.mobile-menu-leave-to .mobile-menu-panel {
  transform: translateY(24px);
}

@media (max-width: 680px) {
  .mobile-nav {
    display: block;
  }
}
</style>
