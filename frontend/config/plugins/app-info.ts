import boxen from 'boxen'
import picocolors from 'picocolors'
import type { Plugin } from 'vite'

export default function appInfo(): Plugin {
  return {
    name: 'appInfo',
    apply: 'serve',
    async buildStart() {
      const { bold, green, cyan, bgGreen } = picocolors
      // eslint-disable-next-line no-console
      console.log(
        boxen(
          `${bold(green(bgGreen('教学管理系统')))}\n${cyan('管理端：')}账号管理与系统配置\n${cyan('教师端：')}班级、题库与教学管理\n${cyan('学生端：')}学习、练习与学情分析\n${cyan('技术栈：')}Vue 3 + TypeScript + Vite`,
          {
            padding: 1,
            margin: 1,
            borderStyle: 'double',
            textAlignment: 'center',
          },
        ),
      )
    },
  }
}
