# 症状 → 原因 → 修法速查

## 样式类

| 症状 | 最可能原因 | 修法 |
|---|---|---|
| 我写的样式完全没生效 | 元素在子组件内部，scoped 命中不到 | 加 `:deep()`，且父锚点在前：`.parent :deep(.inner)` |
| 弹层/下拉样式改不动 | teleport 到 body，不在组件 DOM 树 | 用库的 `popper-class` / `dropdownClassName`，再 `:global(.my-popper .inner)` |
| 样式生效但波及整个页面 | 用了全局类名或裸 `:deep` | 补唯一父锚点；检查是否写在全局样式文件里 |
| 只有默认态变了，hover 又变回去 | 只覆盖了默认态，组件库 hover 规则权重更高 | 一并覆盖 `:hover` / `.is-hover`，或提高一层锚点 |
| 加了 `!important` 才生效 | 权重不足 | 删掉 `!important`，改用"父锚点 + 加一层类"提高权重 |
| 改了 class 名后样式全丢 | 别处（父组件/全局/测试）依赖旧类名 | grep 旧类名，同步更新或保留别名 |
| Tailwind 类被组件库样式压过 | UI 库真实 CSS 规则权重更高 | 父锚点 + `:deep` 提高权重，或关闭库 preflight |
| 生产构建后样式顺序变了 | 打包层叠顺序与 dev 不同 | 用锚点提高权重，别依赖引入顺序 |

## 布局类

| 症状 | 最可能原因 | 修法 |
|---|---|---|
| 改一个元素的 margin，整行跟着动 | 父容器是 flex/grid，`gap` 与 `margin` 叠加 | 间距只用 `gap`，去掉子元素 `margin` |
| 元素被压扁 / 宽度设了没用 | flex 子项 `flex-shrink: 1` 且 `min-width: auto` | 需要固定就 `flex-shrink: 0`；需要收缩就 `min-width: 0` |
| `height: 100%` 无效 | 父链上某层没有确定高度 | 改用 `flex: 1` + `min-height: 0`，或逐层打通高度 |
| `overflow-y: auto` 不滚动 | flex 子项缺 `min-height: 0` | 给滚动容器加 `min-height: 0` |
| 下拉/阴影/弹层被父级裁掉 | 父级 `overflow: hidden` | 改用 teleport 到 body，或调整裁剪策略 |
| `position: absolute` 跑偏 | 定位到更外层的非 static 祖先 | 给目标父容器显式 `position: relative` |
| `position: fixed` 不相对视口 | 祖先有 `transform` / `filter` / `will-change` | 把固定元素 teleport 到 body |
| z-index 调到 9999 还是被盖 | 父级层叠上下文层级更低 | 用层级 token，或把弹层 teleport 到 body |
| 加了 padding 后宽度溢出 | `box-sizing` 为 `content-box` | 设 `box-sizing: border-box`，或改用 `min-width` |
| 移动端尺寸与设计稿对不上 | postcss 单位转换插件未生效或用了固定 px | 确认构建配置，单位与项目适配方案一致 |

## Vue 类

| 症状 | 最可能原因 | 修法 |
|---|---|---|
| 数据变了视图没更新 | 修改了 props 或非响应式对象 / 数组下标赋值 | emit 通知父级；用 `ref` 包对象；用 `splice` 或替换数组 |
| `v-for` 更新错乱 | 用了 index 作 key | 用稳定唯一 id 作 key |
| 组件样式互相影响 | 两个组件用了同名的全局类名 | 各自加 BEM 前缀，全部 scoped |
| 修改后 HMR 没变化 | 热更新失效或缓存 | 重启 dev server 再判断，别急着继续改 |
| `defineProps` 类型报错 | TS 严格模式下类型不匹配 | 用 `withDefaults` 给默认值，或修正类型 |

## 工程类

| 症状 | 最可能原因 | 修法 |
|---|---|---|
| 构建报 `Cannot resolve '@/xxx'` | 别名未在 vite/tsconfig 同步配置 | 两边都配 `paths`；import 用项目既有别名 |
| SCSS 变量未定义 | 构建未注入全局变量文件 | 配 `additionalData`，或在使用文件里 `@use` |
| 引入组件库样式后全站变形 | 库的 reset 覆盖了项目基础样式 | 调整引入顺序，或关掉库 preflight/reset |
| 开发正常生产样式丢失 | purge 掉动态拼接的类名 | 用完整类名映射表，配置 safelist |

## 诊断顺序（通用）

1. 确认选择器命中：控制台看元素是否带目标 class / `data-v-`
2. 确认被谁覆盖：Styles 面板看被划掉的规则及其来源文件
3. 确认布局约束：往上读三层父容器的 `display` / `overflow` / `height` / `position`
4. 确认渲染位置：元素是否被 teleport 到 body
5. 确认构建侧：重启 dev server，跑一次 `build` 对比
