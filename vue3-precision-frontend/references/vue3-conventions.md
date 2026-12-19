# Vue 3 组件编写约定

新建或修改组件时遵守，保证后续可精调。

## 一、SFC 结构顺序

```vue
<script setup lang="ts">
// 1. import（用项目别名 @/）
// 2. 类型定义
// 3. props / emits
// 4. 状态与计算属性
// 5. 方法
// 6. 生命周期 / 侦听
</script>

<template>
  <!-- 单一根或在必要时用 Fragment，每个可交互元素带锚点类 -->
</template>

<style scoped lang="scss">
/* 局部 token 放最前，再写区块与元素 */
</style>
```

## 二、Props / Emits

```vue
<script setup lang="ts">
interface Props {
  size?: 'sm' | 'md' | 'lg'
  disabled?: boolean
}
const props = withDefaults(defineProps<Props>(), {
  size: 'md',
  disabled: false
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'submit', payload: { id: number }): void
}>()
</script>
```

- `defineProps` / `defineEmits` 用类型声明式（TS 项目）
- 双向绑定用 `defineModel()`（Vue 3.4+）或 `update:modelValue`
- 不要直接修改 props；需要改就 emit 或用局部副本

## 三、状态与复用

- 跨组件状态用 Pinia；同组件内复杂逻辑抽 `composables/useXxx.ts`
- `ref` / `reactive`：基础值用 `ref`，对象用 `reactive` 或直接 `ref<Obj>`
- 计算属性只读，需要写就用 `computed({ get, set })`
- 副作用用 `watch` / `watchEffect`，注意 `watch` 对象需 `{ deep: true }`

## 四、样式与模板联动

视觉状态用 class 绑定，不要在模板里写内联样式（难以覆盖、难以维护）：

```vue
<template>
  <button
    class="user-card__btn"
    :class="[`user-card__btn--${size}`, { 'is-disabled': disabled }]"
    :disabled="disabled"
    @click="emit('submit', { id })"
  >
    <slot />
  </button>
</template>
```

- 需要动态数值（如进度条宽度）才用 `:style`，且值来自计算属性
- 条件渲染：`v-if` 用于结构切换，`v-show` 用于频繁切换的显隐（避免布局重排）

## 五、可访问性与健壮性

- 交互元素用原生语义标签（`button` / `a`），不要 `div + @click`
- 图标按钮补 `aria-label`
- 超长文本：确认是否有 `text-overflow: ellipsis` / `line-clamp`，别让布局被撑破
- 空数据 / 加载 / 错误三态都要有兜底渲染

## 六、修改已有组件时的注意事项

- 先读完整的 `<script setup>`，理解 props 来源与事件流，再改
- 改模板结构会增加/删除节点，需同步检查：父组件 `:deep`、CSS 相邻选择器（`+` / `~`）、`nth-child` 选择器
- 删除 class 前先 grep，确认没有别处依赖它（全局样式、测试、父组件选择器）
