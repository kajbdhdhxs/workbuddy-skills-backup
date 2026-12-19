# 查询构造法（Query Craft）

**这个文件取代了原来的"术语词典 + 技术映射表"。** 原因是诚实的：

- 词典永远不全——写进去的只是"当时想到的那些"，而真正的盲区恰恰是没想到的那些
- 词典必然滞后——新术语每年都在长，文件更新速度永远追不上
- **AI 缺的不是知识，是"去查的动作"**——大概率知道 skeleton screen，问题是没想到要去找

所以本地不存答案，只存**怎么查**。知识会腐烂，方法不会。

---

## 一、五种查询模式

### 模式 1 · 描述性定名（不知道叫什么时用）

**这是最重要的一种。** 用户描述了一个效果，但你不知道业界管它叫什么。

```text
"<最直白的物理描述，英文>" UI pattern name
what is it called when <英文描述>
<英文描述> design pattern terminology
```

示例：

| 用户说 | 查询 |
|--------|------|
| 加载时先显示灰块 | `"gray placeholder blocks while loading" UI pattern name` |
| 往下拉一下就刷新 | `what is it called when you pull down to refresh` |
| 依赖挂了就别一直等 | `pattern to fail fast when dependency is down` |
| 先显示成功失败再退回 | `UI pattern show success before server confirms` |

**关键纪律：用最直白的物理描述，不要用你猜的行业黑话。**
猜错黑话（比如把 skeleton 猜成 "loading placeholder component"）会把搜索带到错误方向；
而 `"gray placeholder blocks"` 这种大白话，搜索引擎反而能命中。

### 模式 2 · 术语落地（知道名字后）

```text
<term> library
<term> npm package
<term> best implementation <year>
术语中文翻译 + 库
```

### 模式 3 · 现状对比（选型时）

```text
<A> vs <B> vs <C> <year>
best <term> library <year>
<term> production experience
```

**甄别纪律**：对比文章是 SEO 垃圾的重灾区。只看有明确日期、且不早于 12 个月的内容；
文章里的 stars / 下载量一律自己去核（`check_pkg.py`），别信二手数字。

### 模式 4 · 死亡验证（防推荐已死的东西）

```text
<lib> deprecated
<lib> still maintained
<lib> alternative
<lib> github archived
```

配合 `scripts/check_pkg.py` 双重确认。**搜索能发现脚本看不见的东西**：
官方博客宣布进入维护模式、作者跑路、被公司收购后停止开源——这些都写在文章里，不在发版时间上。

### 模式 5 · 原生查漏（防推荐多余的库）

```text
<capability> native browser API
CSS <effect> native
<capability> built into <platform> <year>
```

示例：`dialog element native browser support`、`scroll driven animations CSS`、
`structuredClone browser support`。

→ 技术栈进步最常见的形式不是"出了更好的库"，而是**平台把库吃掉了**。

---

## 二、迭代策略（最多三轮，别无限搜）

```
第 1 轮  描述性定名        → 拿到业界专有名词
第 2 轮  术语 + library    → 拿到候选清单
第 3 轮  候选 + vs/deprecated → 验证并收敛
```

三轮之后仍不确定 → **停下来问用户**，或者明确说"这块我没有把握"。
不要用搜索结果的边角料拼凑出一个看起来完整的答案。

**换不出结果时的四个降维动作：**

1. 换语言：中文 0 结果 → 英文（绝大多数技术术语英文资料多一个量级）
2. 换抽象层级：`拖拽` → `reorderable list` → `sortable`（越具体越好搜）
3. 找 awesome 列表：`awesome <domain>` 是最快的全景入口
4. 抄同行作业：`how does <产品名> implement <功能>`（Linear / Notion / Figma 的技术博客）

---

## 三、从结果里抽什么（甄别）

| 优先级 | 信息源 | 说明 |
|--------|--------|------|
| 高 | 官方文档 / 官方博客 / GitHub README | 权威、有版本信息 |
| 中 | 有日期的技术博客、工程团队复盘 | 有真实踩坑，但要核对时效 |
| 低 | 对比榜单站、聚合站 | 常有过时与推广内容，只当线索 |
| 弃 | 无作者、无日期、通篇形容词 | SEO 垃圾 |

抽取顺序：

1. **先抽名词**（这叫什么）→ 拿到术语
2. **再抽候选**（有哪些实现）→ 拿到名字
3. **后抽边界**（什么情况下别用）→ 这是最有价值的一栏
4. 数字类信息（下载量/星数/体积）→ **不信二手，用脚本核**

---

## 四、什么时候不用搜

- 用户已点名技术栈 → 直接做
- 纯业务逻辑 → 没有轮子可找
- 需求极小（一个工具函数）→ 直接写
- 已经是自己熟悉的领域，且只需给出方向而非精确版本 → 可以说结论，但要标注"未核验"

---

## 五、这条路的代价（必须承认）

- 每次推荐都要多花 2-3 次搜索，比查表慢
- 搜索质量受索引时效影响，刚发布几个月的东西仍可能漏
- 断网 / 搜索不可用时，能力显著下降（此时只能靠模型自身知识，且必须标注"未核验"）

**但这些都是正确的代价**：慢一点、诚实一点，好过拿着三年前的答案自信地误导用户。
