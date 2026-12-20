<template>
  <svg
    class="svg-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(d, i) in paths" :key="i" :d="d" />
    <circle v-for="(c, i) in circles" :key="'c' + i" :cx="c.cx" :cy="c.cy" :r="c.r" />
    <rect v-for="(r, i) in rects" :key="'r' + i" :x="r.x" :y="r.y" :width="r.w" :height="r.h" :rx="r.rx" />
    <line v-for="(l, i) in lines" :key="'l' + i" :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2" />
  </svg>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{ name: string; size?: number | string }>(), {
  size: 20,
})

// 统一线性图标库（stroke 1.6，语义色随 currentColor）
const ICONS: Record<string, { p?: string[]; c?: { cx: number; cy: number; r: number }[]; r?: { x: number; y: number; w: number; h: number; rx?: number }[]; l?: { x1: number; y1: number; x2: number; y2: number }[] }> = {
  // 工作台 / 仪表盘
  dashboard: {
    r: [{ x: 3, y: 3, w: 7, h: 7, rx: 1.5 }, { x: 14, y: 3, w: 7, h: 7, rx: 1.5 }, { x: 3, y: 14, w: 7, h: 7, rx: 1.5 }, { x: 14, y: 14, w: 7, h: 7, rx: 1.5 }],
  },
  // 数据分析 / 图表
  chart: {
    p: ['M3 3v18h18'],
    l: [{ x1: 7, y1: 16, x2: 7, y2: 10 }, { x1: 12, y1: 16, x2: 12, y2: 7 }, { x1: 17, y1: 16, x2: 17, y2: 13 }],
  },
  // 用户管理（多人）
  users: {
    p: ['M17 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2'],
    c: [{ cx: 10, cy: 7, r: 4 }],
  },
  // 文件 / 文档
  file: {
    p: ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6'],
  },
  // 通知公告 / 铃铛
  bell: {
    p: ['M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9', 'M13.73 21a2 2 0 0 1-3.46 0'],
  },
  // 邮件
  mail: {
    r: [{ x: 2, y: 4, w: 20, h: 16, rx: 2 }],
    p: ['M22 6l-10 7L2 6'],
  },
  // 个人中心 / 用户
  user: {
    p: ['M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2'],
    c: [{ cx: 12, cy: 7, r: 4 }],
  },
  // 系统配置 / 齿轮
  gear: {
    c: [{ cx: 12, cy: 12, r: 3 }],
    p: ['M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z'],
  },
  // 退出登录（门 + 箭头）
  logout: {
    p: ['M10 17l5-5-5-5', 'M15 12H3'],
    l: [{ x1: 21, y1: 3, x2: 21, y2: 21 }],
  },
  // 系统日志 / 列表
  log: {
    p: ['M8 6h13', 'M8 12h13', 'M8 18h13'],
    c: [{ cx: 3.5, cy: 6, r: 0.5 }, { cx: 3.5, cy: 12, r: 0.5 }, { cx: 3.5, cy: 18, r: 0.5 }],
  },
  // 接口文档 / 信息
  info: {
    c: [{ cx: 12, cy: 12, r: 10 }],
    l: [{ x1: 12, y1: 16, x2: 12, y2: 12 }, { x1: 12, y1: 8, x2: 12.01, y2: 8 }],
  },
  // 知识库 / 书本
  book: {
    p: ['M4 19.5A2.5 2.5 0 0 1 6.5 17H20', 'M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z'],
  },
  // 题库试卷 / 试卷文档
  paper: {
    p: ['M9 11l3 3L22 4', 'M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11'],
  },
  // 网站配置 / 地球
  globe: {
    c: [{ cx: 12, cy: 12, r: 10 }],
    p: ['M2 12h20', 'M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z'],
  },
  // 安全配置 / 盾牌
  shield: {
    p: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'],
  },
  // 登录配置 / 钥匙
  key: {
    p: ['M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4'],
  },
  // 客户端配置 / 显示器
  monitor: {
    r: [{ x: 2, y: 3, w: 20, h: 14, rx: 2 }],
    l: [{ x1: 8, y1: 21, x2: 16, y2: 21 }, { x1: 12, y1: 17, x2: 12, y2: 21 }],
  },
  // 班级学生 / 班级（多人头像）
  classes: {
    p: ['M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2', 'M22 21v-2a4 4 0 0 0-3-3.87', 'M16 3.13a4 4 0 0 1 0 7.75'],
    c: [{ cx: 8.5, cy: 7, r: 4 }],
  },
  // 编辑 / 铅笔
  edit: {
    p: ['M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7', 'M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z'],
  },
  // 重置 / 刷新
  refresh: {
    p: ['M23 4v6h-6', 'M1 20v-6h6', 'M3.51 9a9 9 0 0 1 14.85-3.36L23 10', 'M1 14l4.64 4.36A9 9 0 0 0 20.49 15'],
  },
  // 删除 / 垃圾桶
  trash: {
    p: ['M3 6h18', 'M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2', 'M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6', 'M10 11v6', 'M14 11v6'],
  },
  // 添加 / 加号
  plus: {
    l: [{ x1: 12, y1: 5, x2: 12, y2: 19 }, { x1: 5, y1: 12, x2: 19, y2: 12 }],
  },
  // 视频
  video: {
    p: ['M23 7l-7 5 7 5V7z'],
    r: [{ x: 1, y: 5, w: 15, h: 14, rx: 2 }],
  },
  // 大纲文档（列表）
  outline: {
    p: ['M8 6h13', 'M8 12h13', 'M8 18h13'],
    c: [{ cx: 3.5, cy: 6, r: 0.5 }, { cx: 3.5, cy: 12, r: 0.5 }, { cx: 3.5, cy: 18, r: 0.5 }],
  },
  // 幻灯片
  slides: {
    r: [{ x: 2, y: 3, w: 20, h: 14, rx: 2 }],
    p: ['M8 21h8', 'M12 17v4', 'M9 9h6', 'M9 12h3'],
  },
  // 试卷（带对勾的文档）
  exam: {
    p: ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6', 'M9 15l2 2 4-4'],
  },
  // 普通文档
  doc: {
    p: ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6', 'M8 13h8', 'M8 17h5'],
  },
  // 收起侧栏（面板 + 左折叠箭头）
  panel: {
    r: [{ x: 3, y: 4, w: 18, h: 16, rx: 2 }],
    l: [{ x1: 9, y1: 4, x2: 9, y2: 20 }, { x1: 15, y1: 10, x2: 12, y2: 12 }, { x1: 15, y1: 14, x2: 12, y2: 12 }],
  },
  // 切换账号（方框 + 左右双向箭头，对齐参考图）
  'switch-account': {
    r: [{ x: 2.5, y: 4, w: 19, h: 16, rx: 2.5 }],
    p: ['M8 12H16', 'M10.5 9.5 8 12l2.5 2.5', 'M15.5 9.5 18 12l-2.5 2.5'],
  },
}

const icon = computed(() => ICONS[props.name] || ICONS.info)
const paths = computed(() => icon.value.p || [])
const circles = computed(() => icon.value.c || [])
const rects = computed(() => icon.value.r || [])
const lines = computed(() => icon.value.l || [])
</script>

<style scoped>
.svg-icon {
  display: block;
  flex: none;
}
</style>
