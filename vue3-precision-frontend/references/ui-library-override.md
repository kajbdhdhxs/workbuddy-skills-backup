# UI 库与原子化 CSS 的安全覆盖

## 通用三层法（适用于任何库）

覆盖优先级：**官方 API > CSS 变量 > 锚点 + `:deep`**

```
1. 组件有没有对应 prop / size / type？          → 用 prop
2. 库有没有暴露主题 token / CSS 变量？          → 改变量（作用在 :root 或局部容器）
3. 都没有？                                    → scoped + 父锚点 + :deep
4. 组件渲染到 body（Dialog/Drawer/Popover）？    → :global + 唯一根锚点，或用库的 popper-class / append-to-body 钩子
```

永远不要：改 `node_modules` 源码、改 `dist` 产物、用 `!important` 硬压。

---

## Element Plus

- 类名前缀：`el-`；状态类：`is-active` / `is-disabled` / `is-focus`
- CSS 变量：`--el-color-primary`、`--el-border-radius-base`、`--el-component-size` 等（2.x 支持运行时改）
- 局部主题：在容器上覆盖变量即可，不影响全站

```scss
.user-card {
  --el-border-radius-base: 8px;   /* 只影响本容器内 */
  --el-component-size: 32px;
}

/* 需要精确到内部节点时：父锚点 + :deep */
.user-card__form :deep(.el-input__inner) {
  height: 32px;
  line-height: 32px;
}

/* 按钮尺寸改不了时用 padding 而非 !important */
.user-card__actions :deep(.el-button--small) {
  padding: 5px 11px;
}
```

- 弹层类（`el-dialog` / `el-select` 下拉 / `el-tooltip`）默认或可选 teleport 到 body：
  - 优先用组件属性：`popper-class="user-card__popper"`、`append-to-body`
  - 再用 `:global(.user-card__popper .el-select-dropdown__item) { ... }`
- `el-table` 内部样式：`cell-class-name` / `header-cell-class-name` / `row-class-name` 比 `:deep` 更可控

## Naive UI

- 几乎不注入全局 CSS，样式靠 CSS-in-JS，**类名会被编译**（不要依赖类名选择器）
- 首选 `n-config-provider` 的 `theme-overrides`

```vue
<n-config-provider :theme-overrides="themeOverrides">
  <user-card />
</n-config-provider>

<script setup>
const themeOverrides = {
  common: { primaryColor: '#3b82f6', borderRadius: '8px', heightMedium: '32px' },
  Button: { paddingMedium: '0 12px', heightMedium: '32px' },
  Input: { heightMedium: '32px' }
}
</script>
```

- 其次用 CSS 变量：`--n-color`、`--n-height`（在 `n-config-provider` 或容器上覆盖）
- 兜底：给自己的元素套 wrapper 类，scoped 写样式（作用于 wrapper 而非组件内部）

## Ant Design Vue

- 类名前缀：`ant-`；CSS 变量：`--ant-color-primary`（v4+）
- Less 变量需构建期配置（`modifyVars` / `vite` 的 `preprocessorOptions`），运行时改不动
- 覆盖写法同 Element Plus：父锚点 + `:deep`

```scss
.user-card__form :deep(.ant-input) { height: 32px; }
```

- 弹层：`getPopupContainer` / `dropdownClassName` 指定挂载点与类名，再 `:global` 覆盖

## Vant（移动端）

- 类名前缀：`van-`；主题靠 `:root` 上的 CSS 变量 `--van-*`
- 局部覆盖：把变量写在容器上，Vant 变量会向上继承

```scss
.user-card {
  --van-button-default-height: 32px;
  --van-button-small-height: 28px;
}
```

- 内部节点：`父锚点 + :deep(.van-cell__title)`
- 注意移动端 `viewport` / `rem` 适配（postcss-px-to-viewport 等），改尺寸时确认单位转换是否生效

## Tailwind / UnoCSS

- 冲突主要来自**层顺序**：`base < components < utilities`，utilities 最后赢
- 自定义组件类写在 `@layer components`，不要写在全局裸位置

```css
@layer components {
  .user-card__btn {
    @apply h-7 px-3 text-sm rounded-md;   /* 仍可被 utilities 覆盖 */
  }
}
```

- 需要"不可被 utilities 覆盖"时才提到更高层或用 `!important` 变体（罕见）
- 与 UI 库混用时：UI 库是真实 CSS 规则，Tailwind 原子类可能被库样式压过 → 用父锚点 + `:deep` 提高权重，或关掉库的 preflight
- 动态类名不要拼接字符串（`class="text-{{color}}"` 会被 purge 掉），用完整类名映射表

## 通用排查：样式不生效时

按序检查：

1. 选择器有没有命中？（控制台 Elements 面板看元素是否带对应 class / `data-v-`）
2. 是不是渲染到了 body（teleport）？→ scoped 命中不到，需 `:global` 或库的 class 钩子
3. 是不是被更高权重压过？（看 Styles 面板里被划掉的规则）
4. 是不是 CSS 变量没继承到？（变量定义在哪个作用域）
5. 是不是样式表加载顺序问题？（`main.ts` 里引入顺序）
6. 是不是缓存 / HMR 没刷新？（重启 dev server 再判断）
