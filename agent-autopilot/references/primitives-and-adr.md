# primitives 地图与 ADR 写法

## primitives 地图

### 是什么

一份描述"系统由哪些可复用部件组成"的文档。不是目录清单，是**部件大纲**：每个部件是什么、负责什么、怎么组合出功能。

### 为什么用结构化格式

用 YAML / JSON，不用 Markdown——因为要对它做确定性检查（比如"每个 primitive 必须有 owner 和验证命令"）。Markdown 做这种检查很麻烦。

### 建议结构

```yaml
primitives:
  surfaces:
    - name: web-ui
      role: 用户网页入口
      validate: npm run test:ui
    - name: worker
      role: 边缘计算任务
      validate: wrangler tail
  auth:
    - name: password
      role: 密码存储与校验
    - name: passkey
      role: 无密码登录
  runtime:
    - name: sandbox
      role: 用户代码执行沙箱
  storage:
    - name: user-db
      role: 用户数据主存
```

### 怎么用在 agent 对话里

- 加需求时先问：现有 primitives 能不能组合出来？要不要扩展某个？
- 发现两个 primitive 重叠 → 讨论合并，而不是各加一个。
- 发现某功能没人用 → 讨论删掉对应 primitive，让代码库缩小而不是指数膨胀。
- 实现 agent 由规划 agent 派生时，规划 agent 直接告诉它"关心这些 primitives"，实现 agent 就不必反复查文档。

### 防过期

文档的风险是过时后传达错误信息。用摩擦日志兜底：agent 发现地图和代码对不上时提 issue 或上报，触发更新。定期体检时对照代码检查地图（归 repo-governance）。

## ADR（架构决策记录）

### 模板

```markdown
# ADR-NNN: <决策标题>

- 状态：accepted | superseded（被哪个取代）
- 日期：YYYY-MM-DD

## 背景
为什么要做这个决策；考虑过哪些取舍；哪些利益相关方受影响。
（这一段通常最长）

## 决策
实际上决定了什么。

## 后果
决策之后会怎样；什么条件变化时会重新审视这个决策。
```

### 用法

- 决策一旦写下来，后续 agent 不用重新发明，也不会违反。
- 方向彻底改变时新建 ADR 并标记旧的 superseded；只是澄清就补充说明。
- ADR 要和 primitives 配对：这个决策产生了/影响了哪些部件。
- ADR 可以写在和 agent 的对话里，让 agent 了解你的决策习惯——下次它会主动为同类决策生成 ADR。
