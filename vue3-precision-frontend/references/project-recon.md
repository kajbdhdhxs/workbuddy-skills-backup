# 项目侦察清单

## 目标

在写任何样式之前，回答四个问题：
1. 这个项目用什么技术栈与样式方案？
2. 全局样式污染点在哪？（"改一处牵连一片"的元凶通常在这里）
3. 目标元素的 DOM 路径是什么？它的父链有什么约束？
4. 项目里有没有同类元素可以照抄？

## 一、必读文件（按优先级）

### 1. `package.json`
- `dependencies`：`vue` 版本（2 / 3）、UI 库、状态库、路由
- `devDependencies`：构建工具、`sass` / `less` / `tailwindcss` / `unocss` / `postcss`
- `scripts`：可用的验证命令（`dev` / `build` / `type-check` / `lint`）

### 2. `src/main.ts`（或 `main.js`）
- **全局样式引入顺序**：顺序决定层叠胜负，后引入的赢
- UI 库注册方式：全量 `app.use(ElementPlus)` 还是按需引入（影响类名与样式注入方式）
- 全局指令、全局插件、全局挂载属性
- 是否引入 reset / normalize

### 3. 全局样式目录（污染点大本营）
常见位置：`src/styles/`、`src/assets/styles/`、`src/theme/`、`src/index.css`
逐项检查：
- 变量文件（`variables.scss` / `theme.css`）：这是**唯一应该复用**的地方
- reset / base：是否对裸标签（`button`、`input`、`div`）下了全局规则
- 是否有针对组件库类名的全局覆盖（`body .el-xxx`、`#app .el-xxx`）
- 是否定义了 `z-index` 层级规范、间距/圆角/色板 token

### 4. 构建配置
- `vite.config.ts` / `vue.config.js`：
  - 路径别名（`@` → `src`），写 import 时必须用项目已有别名
  - CSS 预处理器注入（`additionalData` 自动注入变量文件）
  - PostCSS / Tailwind / UnoCSS 插件
- `tsconfig.json`：`paths` 别名、`strict` 开关（决定类型写法严格程度）

### 5. 路由与页面归属
- `src/router/` 找到目标页面的路由组件
- 注意布局组件（`Layout` / `BasicLayout`）：它可能给所有页面套了统一的 padding、背景、滚动容器

### 6. 目标组件及上下文
- 目标组件本身
- **父组件**（样式可能来自父级 `:deep`）
- **兄弟组件**（共享类名会互相影响）
- 组件库封装层：项目里是否二次封装了 `BaseButton` / `BaseTable`，有就改封装层而不是散落各处

## 二、技术栈识别表

| 依赖特征 | 判定 | 样式覆盖要点 |
|---|---|---|
| `element-plus` | Element Plus | 类名 `.el-*`，SCSS 变量或 CSS 变量 `--el-*`，覆盖需 `:deep` |
| `naive-ui` | Naive UI | 几乎无全局 CSS，优先用 `themeOverrides` / `n-config-provider`，其次 CSS 变量 `--n-*` |
| `ant-design-vue` | Ant Design Vue | 类名 `.ant-*`，CSS 变量 `--ant-*`，less 变量需配置 `modifyVars` |
| `vant` | Vant（移动端） | 类名 `.van-*`，CSS 变量 `--van-*`，主题靠 `:root` 变量覆盖 |
| `tailwindcss` | Tailwind | 用 `@layer components` 写自定义类；注意层顺序（`base` < `components` < `utilities`） |
| `unocss` | UnoCSS | 原子类 + `shortcuts`；自定义规则写在 `uno.config` 的 `shortcuts`/`rules` |
| 仅有 `sass` / `less` | 预处理器手写 | 检查是否有共享变量文件，有就用 |
| 组件内 `<style scoped>` 为主 | 无框架 | 严格遵守唯一锚点规则 |

## 三、全局污染点定位技巧

怀疑"我的样式被别的元素改了"或"我改的样式泄漏了"时，按序 grep：

```bash
# 1. 找全局样式文件里是否有裸标签规则
grep -rn "^\s*\(div\|button\|input\|span\|a\|p\|ul\|li\)\s*{" src/styles src/assets

# 2. 找是否有针对目标类名的全局覆盖（跨文件）
grep -rn "目标类名" src --include=*.css --include=*.scss --include=*.less --include=*.vue

# 3. 找无锚点的 :deep（会打穿到全局）
grep -rn "^\s*:deep(" src --include=*.vue

# 4. 找 !important（优先级军备竞赛现场）
grep -rn "!important" src --include=*.css --include=*.scss --include=*.less --include=*.vue

# 5. 找 id 选择器（高权重，难覆盖）
grep -rn "#[a-zA-Z][a-zA-Z0-9_-]*\s*{" src --include=*.css --include=*.scss --include=*.vue
```

命中位置就是"为什么改不动"的答案，先理解它再决定覆盖策略。

## 四、侦察产出模板

```
【项目画像】
- 技术栈：Vue 3.4 + Vite 5 + TypeScript(strict) + Pinia + Vue Router 4
- UI 库：Element Plus 2.x（全量注册，main.ts 引入 element-plus/dist/index.css）
- 样式方案：SCSS，全局 src/styles/index.scss（含 reset + 裸 button 规则 ⚠️污染点）
- 设计 token：src/styles/variables.scss（间距/色板/圆角），CSS 变量 --app-* 在 :root
- 别名：@ → src
- 目标文件：src/views/user/UserCard.vue:42
- 父链：<el-card>(flex column) → .user-card__footer(display:flex, gap:8px, overflow:hidden)
- 同类参考：src/views/order/OrderCard.vue:38 的 .order-card__btn（高 32px）
- 验证命令：npm run type-check / npm run build / npm run dev
```

把这份画像同步给用户再动手，能提前暴露"目标定位错了"的问题。
