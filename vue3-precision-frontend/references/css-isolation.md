# 样式隔离与层叠控制

## 一、为什么"改一个元素会牵连一片"

三个机制叠加：

1. **选择器命中范围过宽**：`.btn` / `button` / `.el-button` 会命中页面上所有同类节点
2. **样式写在共享层**：全局样式文件、无 `scoped` 的 `<style>`，任何页面都能命中
3. **优先级不可控**：靠 `!important` 或长选择器链压过去，下一处改动需要更高权重，形成军备竞赛

破法：**锚点唯一 + 层级最浅 + 权重够用即可**。

## 二、Vue scoped 的真实行为（必须理解）

`<style scoped>` 通过给当前组件的**所有节点**加 `data-v-xxxxx` 属性，并把选择器编译成 `.foo[data-v-xxxxx]` 实现。关键细节：

| 行为 | 说明 | 影响 |
|---|---|---|
| 组件自身节点 | 自动带 `data-v-` | 直接写 `.foo` 安全 |
| **子组件根节点** | 会带上父组件的 `data-v-` | 父组件可以直接改子组件**根**节点样式 |
| 子组件内部节点 | 不带父组件 `data-v-` | 必须用 `:deep()` 才能命中 |
| `:deep(.x)` | 编译成 `[data-v-xxx] .x` | **锚点必须在前**，否则打穿全局 |
| `:slotted(.x)` | 编译成 `.x[data-v-xxx-s]` | 作用于插槽内容 |
| `:global(.x)` | 不加属性，完全全局 | 最后手段 |

**最常见的踩坑**：写 `:deep(.el-input__inner) { ... }` 而不加父锚点 → 编译成 `[data-v-x] .el-input__inner`，虽然还带 scoped 前缀，但如果该 SFC 是高层组件或写法落在 `:global` 上下文，影响面会扩散。正确写法永远是：

```scss
/* ✅ 父锚点 + :deep，影响面锁死在 .search-form 内部 */
.search-form :deep(.el-input__inner) {
  height: 32px;
}

/* ❌ 无锚点，影响面不可控 */
:deep(.el-input__inner) { height: 32px; }
```

## 三、唯一锚点规范

每个要精调的元素必须有**文件内唯一**的锚点类：

```vue
<template>
  <!-- 区块锚点：kebab-case，语义化 -->
  <section class="user-card">
    <!-- 元素锚点：block__element，状态用 block__element--modifier -->
    <button class="user-card__action-btn user-card__action-btn--primary">
      提交
    </button>
  </section>
</template>
```

规则：
- 命名用 BEM（`block__element--modifier`）或项目既有约定；**先查项目里已有的命名风格，照抄**
- 不用裸标签选择器（`button {}`）、不用 id 选择器
- 不用组件库内部类名直接做顶层选择器（`.el-button {}` ❌）
- 需要给自动化/测试用的钩子，加 `data-el="xxx"`，样式仍用 class

**如果目标元素没有唯一锚点**：先在模板上补锚点类，再写样式。不要为了省一步而用宽泛选择器硬套。

## 四、优先级预算

单条选择器遵守：

- 层级深度 **≤ 3**（`.block .el .inner` 已是上限）
- 权重控制在 `(0, 3, 0)` 以内（3 个类）
- 覆盖组件库默认样式时，**加一层自己的锚点**而不是加 `!important`

```scss
/* ✅ 权重 (0,2,0)，可控 */
.user-card .el-button { padding: 6px 12px; }

/* ❌ 权重失控 + !important，后续无法再覆盖 */
#app .page .user-card .el-button { padding: 6px 12px !important; }
```

层叠顺序（同权重时后者胜）：
1. 引入顺序：`main.ts` 里后引入的样式表赢
2. 组件内 `<style>`：按打包顺序，通常晚于全局样式
3. Tailwind：`base < components < utilities`，utilities 最后赢

## 五、覆盖策略分级（能弱不强）

| 级别 | 手段 | 适用场景 | 风险 |
|---|---|---|---|
| L0 | 组件内 scoped 直接写 | 本组件自有节点 | 无 |
| L1 | scoped + 唯一锚点类 | 本组件内需要精调的元素 | 无 |
| L2 | scoped + 父锚点 + `:deep()` | 子组件内部 / UI 库内部节点 | 中：锚点缺失会扩散 |
| L3 | UI 库官方 API（props / token / themeOverrides / ConfigProvider） | 组件库支持的定制 | 低：升级友好 |
| L4 | `:global()` 包在唯一根锚点下 + 注释说明理由 | L0–L3 都无解 | 高：必须限定根锚点 |

L4 的写法：

```scss
/* 理由：el-dialog 挂载到 body，不在组件 DOM 树内，scoped 无法命中 */
:global(.user-card-dialog .el-dialog__body) {
  padding: 16px;
}
```

## 六、设计 token 使用规则

- 颜色、间距、圆角、字号、层级一律优先用项目已有 token
- 没有 token 时，在**同一文件顶部**定义局部变量，不散落魔数：

```scss
.user-card {
  --card-gap: 12px;      /* 局部 token，后续可整体调整 */
  --card-radius: 8px;
  gap: var(--card-gap);
}
```

- `z-index` 必须使用项目层级变量（如 `--z-dropdown: 1000`），禁止裸写 `9999`

## 七、状态覆盖清单

改视觉时必须一并确认的状态（漏掉就会出现"改完这里那里又不对"）：

- `:hover` / `:active` / `:focus` / `:focus-visible`
- `.is-disabled` / `[disabled]`（UI 库常带 `is-` 前缀类）
- `.is-loading` / 骨架屏
- 空数据态、超长文本溢出态、错误态
- 响应式断点（窄屏 / 平板 / 宽屏）

组件库覆盖时尤其注意：只改了默认态而没改 hover 态，会出现"hover 时又变回原样"。
