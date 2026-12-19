# 布局解耦：为什么改一个元素会带动一片

## 一、六类布局耦合（按出现频率排序）

### 1. 尺寸依赖祖先（最常见）

症状：给元素设了 `height: 100%`，父级一改高就塌；或元素撑不开。

成因：百分比高度需要**父级有确定高度**。链路上任何一层是 `height: auto`，百分比就失效。

修法：
- 需要占满时，优先用 `flex: 1` / `grid` 的 `1fr`，而不是 `height: 100%`
- 必须从根上打通高度链时，逐层确认：根容器 → 布局 → 页面 → 区块，每层都要有确定高度策略
- 宁可让**容器定高、内容滚动**，也不要让子元素依赖祖先高度

```scss
/* ✅ 容器自治：容器自己定高并有滚动策略，子元素内容驱动 */
.user-list {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;          /* flex 子项关键：允许收缩 */
}
.user-list__body {
  flex: 1;
  min-height: 0;          /* 没有这行，overflow 不生效 */
  overflow-y: auto;
}
```

### 2. Flex / Grid 的隐式约束

症状：加了 `margin` 后元素被挤走；元素被压扁；`width` 设了不起作用。

成因：
- flex 子项默认 `min-width: auto`，内容会撑破容器
- flex 子项默认 `flex-shrink: 1`，空间不足时被压缩
- `gap` 与 `margin` 叠加导致间距翻倍

修法：
- 需要不被压缩：`flex-shrink: 0`
- 需要可收缩并能滚动：`min-width: 0` / `min-height: 0`
- 间距只用一种：用了 `gap` 就不要再给子项加 `margin`
- 改间距前先看父容器是不是 `display: flex` / `grid`，是的话优先改 `gap`

### 3. 外边距折叠与溢出

症状：给元素加 `margin-top` 结果顶部空白跑到父元素外面；或元素被父级裁掉。

成因：
- 相邻/父子垂直 margin 折叠
- 父级 `overflow: hidden` 裁剪了子元素的阴影、下拉、弹层

修法：
- 垂直间距优先用父容器的 `padding` 或 `gap`，而不是子元素的 `margin`
- 父级需要裁剪圆角但不裁剪浮层时：用 `overflow: visible` + 子元素 `border-radius`，或把浮层 teleport 到 body
- 阴影/下拉被裁：改用 `<teleport to="body">` 或调整父级 `overflow`

### 4. 定位上下文错乱

症状：`position: absolute` 的元素跑到了意想不到的位置。

成因：`absolute` 相对**最近的 `position` 非 static 祖先**，而不是直觉上的父元素。

修法：
- 明确给目标父容器设 `position: relative`，再放 `absolute` 子元素
- `position: fixed` 在有 `transform` / `filter` / `will-change` 的祖先下会相对该祖先定位，弹层错位的常见元凶

### 5. z-index 军备竞赛

症状：弹层被盖住，越调数字越大越乱。

修法：
- 用项目层级 token（`--z-header`、`--z-dropdown`、`--z-modal`、`--z-toast`），禁止裸魔数
- 层级只在**同一层叠上下文**内可比；父级 `z-index` 低，子元素写 9999 也没用
- 弹层类组件优先用组件库的 `append-to-body` / `teleport`，别硬调 z-index

### 6. 盒模型与缩放

症状：设了 `width: 100px` 加 `padding` 后实际 120px，布局被撑开。

修法：确认项目是否全局设了 `box-sizing: border-box`（多数 reset 有）。没有就给元素显式加，或改用 `flex-basis` / `min-width`。

## 二、安全改动顺序

改任何元素前，按此顺序读代码，能避开 90% 的"牵连"：

1. 目标元素自身：`display` / `width` / `height` / `margin` / `padding` / `position`
2. 父容器：`display`（是否 flex/grid）、`gap`、`overflow`、`height`、`position`
3. 祖父容器：同上，确认高度链与滚动策略
4. 兄弟元素：是否共享类名、是否受 `gap` / `flex` 影响
5. 全局样式：是否有裸标签规则命中该元素

## 三、容器自治原则

每个容器对自己的三件事负责，不向上依赖、不向外溢出：

- **内边距**：容器自己定 `padding`，子元素不用 `margin` 顶开边界
- **尺寸策略**：容器自己决定定高还是内容驱动
- **滚动策略**：容器自己决定 `overflow`，并配 `min-height: 0`（flex 场景）

满足这三条后，改任何单个元素都不会影响邻居。

## 四、诊断 snippet

在浏览器控制台排查"到底是什么在影响这个元素"：

```js
// 查看目标元素计算样式中，每个属性的来源规则
const el = document.querySelector('.user-card__action-btn');
const cs = getComputedStyle(el);
['height','padding','margin','display','position','overflow'].forEach(p =>
  console.log(p, '=', cs[p])
);

// 往上找定位上下文与滚动容器
let n = el.parentElement;
while (n && n !== document.body) {
  const s = getComputedStyle(n);
  if (s.position !== 'static') console.log('定位上下文:', n.className, s.position);
  if (s.overflow !== 'visible') console.log('滚动/裁剪容器:', n.className, s.overflow);
  if (s.display.includes('flex') || s.display.includes('grid')) console.log('弹性容器:', n.className, s.display, 'gap=' + s.gap);
  n = n.parentElement;
}
```
