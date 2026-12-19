# 术语锚点（中文 → 英文查询词）

**定位声明：这不是知识库，只是翻译/拼写工具。**

用途只有一个：用户用中文描述、而英文检索质量更高时，把描述转成能直接扔进搜索引擎的词。
它**不提供任何候选库、不给结论、不判断哪个好**——那些一律靠实时搜索与核活。

- 表里没有的词 → **直接跳过它**，用 `query-craft.md` 的描述性查询，不要在这里硬找
- 有多个叫法 → 优先用最通用的英文名
- 不确定拼写 → 用描述性查询，不要拼错的术语

---

## 交互与体验

| 中文 | 英文查询词 |
|---|---|
| 下拉刷新 | pull to refresh |
| 上拉加载 / 无限滚动 | infinite scroll |
| 骨架屏 | skeleton screen |
| 占位微光 | shimmer effect |
| 滚动高亮当前项 | scrollspy |
| 滚动吸顶 | sticky header |
| 侧滑操作 | swipe to action |
| 拖拽排序 | drag and drop sortable |
| 拖拽占位 | drop indicator |
| 乐观更新 | optimistic UI |
| 防抖 / 节流 | debounce / throttle |
| 命令面板 | command palette |
| 自动补全 | autocomplete combobox |
| 级联选择 | cascader |
| 穿梭框 | transfer list |
| 图片裁剪 | image cropper |
| 灯箱看图 | lightbox |
| 手风琴折叠 | accordion collapse |
| 分步表单 | multi step form wizard |
| 新手引导 | onboarding tour coach mark |
| 空状态 | empty state |
| 脏数据离开提醒 | unsaved changes guard |
| 虚拟滚动 | virtual scrolling windowing |
| 瀑布流 | masonry layout |
| 视差 | parallax |
| 页面转场 | page transition view transitions |
| 错误兜底 | error boundary fallback |

## 性能与渲染

| 中文 | 英文查询词 |
|---|---|
| 首屏指标 | LCP FCP web vitals |
| 交互延迟 | INP TBT |
| 掉帧卡顿 | jank long task |
| 代码分割 | code splitting |
| 预加载 | preload prefetch |
| 水合 | hydration |
| 服务端渲染 | SSR SSG ISR |
| 白屏闪烁 | FOUC hydration mismatch |
| 内存泄漏 | memory leak detached DOM |

## 后端与分布式

| 中文 | 英文查询词 |
|---|---|
| 熔断 | circuit breaker |
| 舱壁隔离 | bulkhead isolation |
| 限流 | rate limiting token bucket |
| 背压 | backpressure |
| 雪崩 | cascading failure |
| 缓存穿透 | cache penetration |
| 缓存击穿 | cache breakdown |
| 缓存雪崩 | cache avalanche |
| 缓存并发重建 | cache stampede thundering herd |
| 幂等 | idempotency idempotent consumer |
| 本地消息表 | transactional outbox |
| 分布分表 | sharding partitioning |
| 最终一致 | eventual consistency |
| 深分页 | deep pagination keyset pagination |
| 读写分离 | CQRS |
| 事件溯源 | event sourcing |
| 灰度发布 | canary release |

## 工程化

| 中文 | 英文查询词 |
|---|---|
| 单仓多包 | monorepo |
| 依赖漏洞 | dependency vulnerability CVE |
| 基础设施即代码 | infrastructure as code |
| 混沌工程 | chaos engineering |
| 可观测性 | observability metrics logs traces |
| 蓝绿部署 | blue green deployment |

---

## 使用纪律

1. **先查这张表拿到英文词，再去搜索**——不要用它当答案。
2. **表里没有就跳过**，用描述性查询（`query-craft.md` 模式 1）。
3. **绝不因为表里有这个词，就认为某种技术方案一定存在或一定合适**——那是搜索与核活要回答的问题。
