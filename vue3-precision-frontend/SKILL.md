---
name: vue3-precision-frontend
description: 在 Vue 3 项目中做"可精确控制"的前端开发。先侦察现有技术栈与全局样式污染点，再把模糊需求翻译成精确的改动契约，用唯一锚点加最小 diff 改到目标元素上，最后跑构建与 dev server 自查。当用户要求新建或修改 Vue 3 页面/组件的某个元素、调整样式细节（间距、尺寸、颜色、hover/active/disabled 状态、响应式断点），或排查"改一处牵连一片""样式不生效""被 UI 库覆盖""布局错位""z-index 层级混乱""组件库穿透失败"时使用。
agent_created: true
---

# Vue 3 精细控制前端开发

## 目的

解决 AI 写前端最常见的失败模式：**整页能做出来，但一调某个元素的细节就被其他元素牵连，改不动也改不准**。

根因通常不是"审美不行"，而是四个工程问题：
1. 目标元素没有**唯一锚点**，只能用宽泛选择器命中，于是波及一片
2. 样式写在**错误的层**（全局样式 / 无 scoped / 无锚点的 `:deep`），发生外泄
3. 元素**尺寸与位置依赖祖先容器**，父级 flex/grid/overflow/高度链一改就散
4. 为了改一个按钮**重写整个页面**，引入新的偏差

本 Skill 用「侦察 → 契约 → 定位 → 最小改动 → 验证」五阶段流程逐条封死这些根因。

## 何时使用

- 用户要求改 Vue 3 页面里某个具体元素：改大小、改间距、改颜色、改 hover/disabled 状态、改响应式表现
- 用户反馈"改了一处其他地方跟着变""调不动""样式不生效""被覆盖了"
- 用户要求从零新建 Vue 3 页面/组件，并要求结构清晰、后续能精调
- 涉及 scoped 穿透、UI 组件库覆盖、布局错位、层级（z-index）冲突、断点适配

## 五条铁律

1. **先侦察后动手**：没读完项目画像与目标元素的父链，不写一行样式
2. **唯一锚点**：每个要精调的元素必须有唯一选择器锚点；禁止裸标签选择器、禁止直接选组件库内部类名
3. **最小 diff**：改一个元素最多动一个文件里的一段；禁止顺手重构、禁止整页重写、禁止"顺便优化"无关代码
4. **容器自治**：元素的尺寸与滚动由最近容器负责，不依赖祖先高度；改元素前必须往上读三层父容器
5. **改完必验**：至少跑类型检查/构建，能起 dev server 就起，冒烟到"无编译错误、无控制台报错"

## 工作流

### Phase 0 · 项目侦察（必做，不可跳过）

运行侦察脚本拿到客观画像（脚本位于 `~/.workbuddy/skills/vue3-precision-frontend/scripts/`）：

```bash
python ~/.workbuddy/skills/vue3-precision-frontend/scripts/recon.py <项目根目录>
```

脚本输出：Vue 版本、构建工具、UI 组件库、CSS 方案（SCSS/Less/Tailwind/UnoCSS/CSS Modules）、全局样式文件清单、组件目录结构、tsconfig 别名、可用脚本命令。

脚本跑完后再手动补齐脚本看不到的部分（按优先级）：

1. `src/main.ts` —— 全局样式引入**顺序**、UI 库注册方式、全局指令/插件
2. `src/styles/` 或 `src/assets/styles/` —— **全局污染点大本营**：主题变量、reset、全局标签选择器覆盖
3. 路由文件 —— 目标页面归属哪个路由组件
4. 目标组件本身 + 它的父组件 + 兄弟组件 —— 样式可能来自父级 `:deep` 或全局
5. 项目里已有的同类元素 —— **照抄它的写法**，不引入新范式

产出一份简短《项目画像》并同步给用户（10 行以内）：技术栈、样式方案、全局污染点、目标文件路径、可复用的同类元素参考。

> 详细侦察清单见 `references/project-recon.md`。

### Phase 1 · 需求契约化

把用户的口语需求翻译成**改动契约**，五要素缺一不可：

| 要素 | 内容 | 示例 |
|---|---|---|
| 目标元素 | 文件:行号 或 组件名 + 唯一选择器 + 页面位置 | `UserCard.vue:42` 的 `.user-card__action-btn` |
| 现状 → 期望 | 具体属性与数值，不用"好看点" | `padding: 12px 20px` → `6px 12px`；高 36px → 28px |
| 影响边界 | 明确哪些必须保持原样 | 同页面其他按钮、表格内的按钮不受影响 |
| 状态集合 | 需同时满足的状态 | default / hover / active / disabled / loading / 空数据 / 超长文本 / 窄屏 |
| 验收方式 | 怎么算改对 | 按钮高 28px 且 hover 不变色，列表页按钮仍为 36px |

**信息不足时的处理**：不要凭空猜。按下面优先级处理——
- 能从代码推断的（如同类元素的既有尺寸），**直接推断并明确声明假设**
- 无法推断的（如具体像素值、主题色），一次性把问题问完，最多 4 个，给出推荐默认值

### Phase 2 · 定位与隔离设计

**三步定位法**：

1. **自上而下**：路由 → 页面组件 → 子组件 → 模板中目标节点，确定 DOM 路径
2. **自下而上**：从目标节点往上读 **3 层父容器**，记录每层的 `display` / `flex` / `grid` / `overflow` / `height` / `position`
3. **横向排查**：grep 目标类名与关键文案，确认没有第二处也在改它（全局样式、父组件 `:deep`、主题变量注入）

**覆盖策略决策树**（从弱到强，能弱不强）：

```
目标元素在本组件模板内？
├─ 是 → L1：scoped + 唯一锚点类
└─ 否（子组件根/内部 或 UI 库内部）
   ├─ 组件库是否提供 prop / token / theme API？
   │  ├─ 有 → L3：用官方 API（最稳）
   │  └─ 无 → L2：scoped + :deep + 父锚点限定
   └─ 以上都不行 → L4：:global 包裹 + 唯一根锚点 + 注释说明理由
```

**禁止清单**（出现即判失败）：
- `!important`
- id 选择器（`#app .foo`）
- 组件 `<style>` 里写 `*` 重置、裸标签选择器（`div {}`、`button {}`）
- 无父锚点裸用 `:deep()`（会打穿到全局）
- 为改一个元素而重写整个组件/页面

> 层叠与优先级预算见 `references/css-isolation.md`；布局耦合的成因见 `references/layout-decoupling.md`。

### Phase 3 · 最小改动实施

**编辑规则**：
- 用 Edit 做**定点替换**，不要用 Write 覆盖整个文件
- 一次改动只做一件事；多件事分多次改，每次都能独立验证
- 新增元素时套用 `assets/component-template.vue` 的约定（script setup + scoped + 锚点命名 + token 变量）
- 数值优先用项目已有的设计 token（CSS 变量 / Tailwind 主题 / UI 库 token），没有 token 才写具体值，并在同一文件顶部补一个局部变量
- 交互逻辑同步跟改：改了视觉状态就要同步改对应的 `class` 绑定 / `v-if` 状态 / `emit` 事件

**新建页面的额外要求**（避免以后调不动）：
- 语义化分区：页面 → 区块（section）→ 元素，每层一个锚点类，命名用 BEM 或 `kebab-case` + `__`/`--`
- 每个区块自带内外边距与滚动策略，不靠父级撑
- 骨架先搭好再填样式：先保证结构可定位，再逐层调细节

### Phase 4 · 验证（必做）

按顺序执行：

1. **静态检查**：
   ```bash
   python ~/.workbuddy/skills/vue3-precision-frontend/scripts/style_guard.py <改动的文件或目录>
   ```
   存在 ERROR 时脚本退出码为 1。
   报告危险模式（`!important`、裸 `:deep`、全局泄漏、高度链、`z-index` 魔数等）。ERROR 必须修，WARN 需给出理由。

2. **类型检查 / 构建**（从 `package.json` 的 `scripts` 推断，优先 `type-check`，其次 `build`）：
   ```bash
   npm run type-check   # 或 npm run build
   ```
   报错必须修完再进入下一步。

3. **起 dev server 冒烟**（用户要求跑构建 + dev server 自查）：
   ```bash
   npm run dev
   ```
   后台启动，确认端口可访问、编译无错误、无模块解析失败。发现编译错误回到 Phase 3 修正。

4. **输出《改动报告》**，包含：
   - 改了哪些文件、哪一段（文件:行号范围）
   - 每个改动的意图与对应契约要素
   - 影响边界核对结果（确认声明"不受影响"的元素确实没被动过）
   - 回退方式（改了哪几行可还原）

## 参考资源

| 文件 | 何时读 |
|---|---|
| `references/project-recon.md` | Phase 0，需要完整侦察清单与技术栈识别表 |
| `references/css-isolation.md` | 样式不生效 / 被覆盖 / 需要穿透时 |
| `references/layout-decoupling.md` | 改动牵连其他元素、布局错位、滚动/高度异常 |
| `references/ui-library-override.md` | 需要覆盖 Element Plus / Naive UI / Ant Design Vue / Vant / Tailwind 时 |
| `references/vue3-conventions.md` | 新建组件、需要接入 props/emits/composable 时 |
| `references/troubleshooting.md` | 出现具体症状，需要症状→原因→修法速查 |
| `assets/component-template.vue` | 新建 SFC 时直接套用结构约定 |

## 反模式速查

| 反模式 | 后果 | 正解 |
|---|---|---|
| 为了改按钮重写整个页面 | 引入新偏差，越改越乱 | 定点 Edit，一次一件事 |
| `.el-button { ... }` 全局覆盖 | 全站按钮一起变 | `.my-block :deep(.el-button) { ... }` |
| 用 `!important` 压过去 | 优先级军备竞赛，后面更难改 | 加一层自己的锚点提高权重 |
| 子元素写 `height: 100%` 依赖父级 | 父级一改就塌 | 容器自己定高，子元素内容驱动 |
| 直接改组件库源码或 node_modules | 升级即失效 | 用官方 token/props 或 `:deep` 覆盖 |
| 改完不跑构建就交付 | 语法/类型错误流到用户手里 | Phase 4 三步验证 |
