<script setup lang="ts">
// 约定：import → 类型 → props/emits → 状态 → 方法 → 生命周期
import { computed, ref } from 'vue'

interface Props {
  size?: 'sm' | 'md' | 'lg'
  disabled?: boolean
}
const props = withDefaults(defineProps<Props>(), {
  size: 'md',
  disabled: false,
})

const emit = defineEmits<{
  (e: 'submit', payload: { id: number }): void
}>()

// 状态驱动视觉：用 computed 输出 class / style，不要在模板里拼样式
const rootClass = computed(() => [
  'demo-card',
  `demo-card--${props.size}`,
  { 'is-disabled': props.disabled },
])

const loading = ref(false)

function handleClick() {
  if (props.disabled || loading.value) return
  loading.value = true
  emit('submit', { id: 1 })
}
</script>

<template>
  <!-- 区块锚点：kebab-case；元素锚点：block__element；状态：is-xxx / block__el--modifier -->
  <section class="demo-card" :class="rootClass">
    <header class="demo-card__header">
      <h3 class="demo-card__title">
        <slot name="title">标题</slot>
      </h3>
    </header>

    <!-- 容器自治：body 自己负责滚动，不依赖祖先高度 -->
    <div class="demo-card__body">
      <slot />
    </div>

    <footer class="demo-card__footer">
      <button
        class="demo-card__action-btn"
        :disabled="disabled || loading"
        :aria-busy="loading"
        @click="handleClick"
      >
        {{ loading ? '提交中…' : '提交' }}
      </button>
    </footer>
  </section>
</template>

<style scoped lang="scss">
/* 1) 局部 token 放最前：后续调细节只改这里 */
.demo-card {
  --card-gap: 12px;
  --card-radius: 8px;
  --card-padding: 16px;
}

/* 2) 区块：自带内边距与布局策略，不靠父级撑 */
.demo-card {
  display: flex;
  flex-direction: column;
  gap: var(--card-gap);
  padding: var(--card-padding);
  border-radius: var(--card-radius);
  background: var(--app-bg-card, #fff);
}

/* 3) 滚动容器：flex 场景必须 min-height:0，否则 overflow 不生效 */
.demo-card__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

/* 4) 元素锚点：唯一、语义化；状态类覆盖完整 */
.demo-card__action-btn {
  height: 32px;
  padding: 0 12px;
  border: none;
  border-radius: var(--card-radius);

  &:hover:not(.is-disabled) { /* hover */ }
  &:active:not(.is-disabled) { /* active */ }
  &:focus-visible { /* 键盘可达性 */ }
  &.is-disabled { opacity: 0.5; cursor: not-allowed; }
}

/* 5) 尺寸变体：用 token 差值，不重写整块样式 */
.demo-card--sm .demo-card__action-btn { height: 28px; }
.demo-card--lg .demo-card__action-btn { height: 40px; }

/* 6) 覆盖组件库：父锚点 + :deep，绝不裸写 :deep 或 !important */
/* .demo-card__body :deep(.el-input__inner) { height: 32px; } */

/* 7) 空/加载/超长三态兜底 */
.demo-card__body:empty::before {
  content: '暂无数据';
  color: var(--app-text-muted, #999);
}
</style>
