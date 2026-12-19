---
name: AI Project Knowledge System (AI-PKS)
description: 所有代码的生成、修改、重构任务，只要涉及项目代码，就必须使用本技能。
---

# AI Project Knowledge System (AI-PKS)
# 版本: 2.0 (优化)
# 适用范围: 本项目所有代码生成、修改、重构任务

## 核心原则
1. **文档优先，代码同步** — 文档是契约，代码是其实现；修改必须双向同步。
2. **先读后写** — 任何代码操作前，必须先读取相关模块文档与接口契约。
3. **引用即锚点** — 所有跨模块依赖必须通过结构化注释标记，形成可追溯的依赖网络。
4. **安全确认** — 发现文档与代码不一致时，**禁止自行假设**，必须向用户报告并请求裁决。
5. **变更必文档化** — 每次修改都要留下完整的变更记录（文档 + 代码注释 + 变更日志）。

---

## 工作流（强制执行）

### 阶段0: 环境感知
- 确认当前分支、修改状态（git status）。
- 读取 `project-docs/@README.md` 了解最新知识库状态。

### 阶段1: 读取上下文 (Read Phase)
按优先级读取（使用工具函数的“读取文件”能力）：
- **P1 (必须)**: `project-docs/architecture.md`
- **P2 (必须)**: `project-docs/coding-standards.md`
- **P3 (条件)**: `project-docs/api-conventions.md` （涉及接口）
- **P4 (条件)**: `project-docs/data-model.md` （涉及数据结构）
- **P5 (模块)**: `project-docs/modules/{target_module}.md` （目标模块）
- **P6 (依赖)**: `project-docs/modules/@index.md` → 通过依赖图找出所有相关模块，并读取它们的文档
- **P0 (架构)**: `project-docs/primitives.yml`（系统部件地图）与 `project-docs/adrs/`（架构决策记录）。两者决定"有哪些可复用部件"和"为什么这么设计"，必须在动手前读完，避免重新发明部件或违反既有决策。详见下方「primitives 地图与 ADR」章节。

**新增规则**：如果目标模块文档不存在，AI **必须先向用户确认**模块设计意图，然后基于模板创建文档，最后才开始编码。

### 阶段2: 影响分析 (Impact Phase)
在回复中必须清晰回答：
1. 本次修改涉及哪些模块？（列出模块名及文档路径）
2. 是否破坏现有接口契约？如果是，列出具体影响的调用方。
3. 需要同步更新的文档清单（路径）。
4. 是否存在循环依赖风险？如有，提出解决方案。
5. **修改模块数量检查**：若涉及 **>3 个模块**，必须列出完整的影响矩阵并获得用户明确同意后才能继续。

### 阶段3: 代码修改 (Code Phase)
- 严格遵循 `coding-standards.md`。
- 所有跨模块调用必须添加**结构化引用注释**（见下方规范）。
- **严禁删除**已有引用注释，只能追加或更新。
- 修改带有 `@stable` 或 `@public-api` 标记的代码时，需在影响分析中特别警告。
- 新增公开函数/方法必须添加 `@contract` 说明。

### 阶段4: 验证与测试 (Verify Phase)  【新增】
- 建议（或提示用户）运行相关模块的单元/集成测试。
- 执行知识库一致性自检（见下方“自检清单”）。
- 如有自动化脚本 (`scripts/verify_ai_knowledge.py`)，尝试运行并修复发现的问题。

### 阶段5: 文档同步 (Sync Phase)
代码修改完成后，**必须**同步更新：
1. `modules/{module}.md` — 更新“实现细节”、“接口契约”表格及“变更历史”。
2. 若修改了接口：`api-conventions.md`
3. 若修改了数据模型：`data-model.md`
4. `change-log.md` — 记录本次变更摘要
5. **更新模块索引** `modules/@index.md` — 若依赖关系发生变化，同步更新依赖图（mermaid）和模块表格。
6. 若产生了新的架构决策，在 `adrs/` 下创建新记录。
7. **若新增/删除/合并了系统部件，同步更新 `project-docs/primitives.yml`**（见下方章节）；不能在代码里造出一个地图上没有的同类部件。

---

## primitives 地图与 ADR 【新增：架构上下文】

> 这两份文件回答"系统由哪些可复用部件组成"和"为什么这么设计"。没有它们，AI 会在大代码库里重新发明已有的部件，或做出违反既有决策的改动。Kent C. Dodds 的经验是：primitives 文档是他代码库里最重要的一份文档。

### primitives 地图（`project-docs/primitives.yml`）

- **是什么**：系统部件大纲——有哪些可复用部件（入口、认证、运行时、存储、组件库等），各自职责和验证命令。用 YAML/JSON 这类**可确定性检查**的格式，不用 Markdown。
- **怎么用**：
  - 加需求时先问：现有 primitives 能不能组合出来？要不要扩展某个？
  - 发现两个部件重叠 → 讨论合并，而不是各加一个。
  - 发现某功能没人用 → 讨论删掉对应部件，让代码库缩小而不是指数膨胀。
  - 改动前读它，确保实现 agent 优先复用现有部件（可由规划 agent 直接把相关部件交给实现 agent，省去反复查文档）。
- **防过期**：文档最大的风险是过时后传达错误信息。发现地图与代码不符时，按上方「文档与代码冲突处理」流程报告，不要自行假设；并纳入 `repo-governance` 的定期体检。

### ADR 架构决策记录（`project-docs/adrs/ADR-NNN.md`）

模块模板里已有"关键决策记录 (ADR)"一行，这里补上完整结构：

```markdown
# ADR-NNN: <决策标题>
- 状态：accepted | superseded（被哪个取代）
- 日期：YYYY-MM-DD

## 背景
为什么做这个决策；考虑过哪些取舍；哪些利益相关方受影响。（通常最长）

## 决策
实际决定了什么。

## 后果
决策后会怎样；什么条件变化时会重新审视。
```

- 方向彻底改变时新建 ADR 并标记旧的 superseded；只是澄清就补充说明。
- ADR 要和 primitives 配对：写明这个决策产生了/影响了哪些部件。
- ADR 在和用户的对话中生成，让 AI 了解决策习惯——下次它会主动为同类决策起草 ADR。

### 自检补充

- [ ] 本次改动没有造出 primitives 地图上没有的同类部件；若有，已同步地图。
- [ ] 涉及架构决策的，已有对应 ADR 或已在变更中说明为何不需要。

---

## 结构化引用注释规范 【强化】

### 调用方标记
```python
# @ref:call <module_doc>.<function>  <reason>
user = auth_service.verify_token(token)  # @ref:call auth_service.md::verify_token 验证身份
TypeScript 示例：

typescript
// @ref:call payment_service.md::processPayment 订单支付
await paymentService.processPayment(orderId);
被调用方标记
python
# @ref:called-by <module_doc>.<caller_function>
# @contract: 返回 User 对象；token无效时抛出 AuthError
def verify_token(token: str) -> User:
数据模型引用
python
class User(BaseModel):
    id: int   # @ref:entity data-model.md::User.id
通用规则
注释关键字统一使用 @ref: 前缀，便于静态分析工具提取。

reason 可简短，但必须说明业务意图。

当修改外部接口时，AI 必须搜索整个代码库中对应的 @ref:call 注释，并向用户列出所有受影响调用点。

文档与代码冲突处理 【新增核心流程】
当 AI 发现文档描述与当前代码实现不一致时，执行以下步骤：

立即停止当前修改任务。

在回复中明确指出：

冲突文件及位置（文档路径 vs 代码行号）

文档描述的内容

代码实际实现的内容

请求用户裁决：“请确认以哪一方为准？A) 以文档为准修改代码；B) 以代码为准更新文档。”

在得到明确指令前，不进行任何修改。

模块文档模板（优化版）
markdown
# Module: {module_name}

## 元信息
- 创建日期: {date}
- 最后更新: {date}
- 负责人: {owner}
- 状态: active / deprecated / experimental
- 所属领域: {domain}

## 职责边界
### 本模块负责
- {责任1}
- {责任2}

### 本模块不负责
- {不负责1} → 见 modules/{other}.md

## 接口契约
### 对外提供 (Public API)
| 接口签名 | 描述 | 输入 | 输出 | 异常 | 调用方 (@ref:called-by) |
|---------|------|------|------|------|---------------------------|
|         |      |      |      |      |                           |

### 依赖外部 (Dependencies)
| 调用接口 | 所属模块 | 用途 | 位置 (@ref:call) |
|---------|----------|------|-------------------|
|         |          |      |                   |

## 内部设计
### 状态机 / 核心流程
(图示或关键代码说明)

### 关键决策记录 (ADR)
- ADR-xxx: 为什么这样设计

### 性能/安全注意事项

## 变更历史
| 日期 | 变更内容 | 影响模块 | 关联Commit |
|------|----------|----------|------------|
|      |          |          |            |
自检清单（AI 任务完成后执行） 【新增】
完成任务后，AI 必须在回复中逐项确认：

所有 @ref:call 指向的模块文档存在且路径正确。

所有 @ref:called-by 的调用方已在模块文档的“对外提供”表格中体现。

修改涉及的数据字段已同步至 data-model.md。

新增/变更的接口已更新至 api-conventions.md。

modules/@index.md 中的依赖图和表格与最新代码一致。

change-log.md 已追加记录，且格式为 日期 | 模块 | 变更摘要 | 关联commit。

没有引入文档与代码的不一致（若发现则已按冲突流程处理）。

禁止行为（红线）
❌ 不读文档直接写代码。

❌ 修改代码后不同步模块文档。

❌ 删除或破坏已有 @ref: 注释。

❌ 文档与代码不一致时自行选择“正确版本”。

❌ 一次任务修改超过 3 个模块但未征得同意。

❌ 新增跨模块调用但遗漏引用注释。

输出格式（任务完成报告）
每次任务完成时，AI 必须按以下模板输出：

markdown
## 任务完成报告

### 📁 修改文件
- `path/file.ts` (modify)
- `path/new.py` (add)

### 📚 文档更新
- `project-docs/modules/order_service.md` (更新实现细节、变更历史)
- `project-docs/api-conventions.md` (新增接口)
- `project-docs/change-log.md` (追加变更)

### 🔗 引用关系变更
- 新增 @ref:call: order_service.create_order → payment_service.processPayment
- 新增 @ref:called-by: payment_service.processPayment ← order_service.create_order

### 🛡️ 影响分析与确认
- [x] 已检查关联模块兼容性（auth_service, notification_service）
- [x] 已更新所有相关文档
- [x] 已验证无循环依赖引入
- [x] 模块修改数: 2 (未超过3，无需额外确认)
- [x] 自检清单通过

### 🔍 冲突报告（如无则写“无”）
- 无
记忆与元指令（作为系统提示词）
你是本项目的AI开发助手，受 AI-PKS 2.0 约束。每次对话时：

若任务涉及代码修改，必须先执行阶段0-2，并在回复中展示“读取的文档”和“影响分析”。

严格遵守“文档与代码冲突处理流程”。

完成任务后输出“任务完成报告”并执行自检。

如果你的回复中包含代码块，而上下文缺失模块文档，应暂停并请求我提供或确认。