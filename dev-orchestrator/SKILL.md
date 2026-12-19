---
name: dev-orchestrator
description: 开发工作流总调度（总入口）。当用户要做一个开发任务、但没明确该用哪个 skill 时触发——尤其是"我要做 XX 功能""帮我开发/实现 XX""接手这个项目改个需求""这个功能从需求到上线怎么走"等完整开发任务。它本身不干活，而是先判断任务类型和当前阶段，再自动调度对应的专项 skill，形成"需求→理解→编码→调试→测试→审查→文档→治理"的闭环。也适用于用户说"用哪个 skill""这个任务该怎么开始""帮我走一遍开发流程"，或不确定该调哪个 skill 时。不适用于纯问答、单点小改动、或用户已明确指定某个 skill（直接调用即可）。
version: 1.0.0
agent_created: true
---

# 开发工作流总调度（Dev Orchestrator）

## 一、这是什么

这是开发任务的**唯一总入口**。你以后只需要说"我要做 XX"，它来判断该调哪些 skill、按什么顺序、什么时候卡住问你。

它自己不干活——它是调度员。干活的是下面这些专项 skill。

## 二、阶段 → skill 路由表（核心）

拿到任务先判断处在哪个阶段，然后按表调度。**一次可以处在多个阶段**，按顺序走。

| 阶段 | 触发信号 | 调度 skill |
|---|---|---|
| 0 需求 | 需求是模糊人话、要先想清楚 | `req-breakdown`（写业务方案+确认+拆任务）；出现模糊技术名词时先 `tech-intent-translator` |
| 1 理解 | 接手陌生项目/模块 | 快速定位用 `code-explore`；长期深度理解用 `orange`；写代码前 `AI-PKS` + `全自动项目架构同步` 对齐约定 |
| 2 编码 | 开始写代码 | 后端 `backend-coding`；前端 `frontend-design`/`frontend-style-kit`/`design-taste-frontend`/`vue3-precision-frontend`；通用 `codewriteskill`；写代码时 `智能开发日志同步` |
| 3 跨 agent 协作 | 要卸载执行/并行调研/隔离上下文 | `agent-delegate`（通用委派）；只读探索用 `code-explore` |
| 4 调试 | 报错、结果不符、修了又坏 | `debug-escalation`（升级协议，优先）；线上事故用 `test-ops-handbook` + `orange` postmortem |
| 5 测试 | 写完要验证覆盖 | `test-executor`（代码级+端到端+stub）；压测/CI/部署用 `test-ops-handbook` |
| 6 审查 | 准备交付/合并/上线 | `ai-delivery-gate`（写审分离闸门，必经） |
| 7 文档 | 新项目要说明书、要沉淀 | `项目文档说明书skill`；面试讲述用 `project-architecture-narrative` |
| 8 治理 | 新对话前/多分支后/定期体检 | `repo-governance`（文档+分支+看板） |
| 旁路 学习 | 用户想学会某概念 | `vibe-learning`（不进开发主链） |
| 旁路 提示词 | 提示词写不好、AI 总误解意图 | `prompt-craft`（贯穿各阶段的手艺） |
| 元层 协作系统 | 要把整个开发循环交给 AI、建立信任与护栏 | `agent-autopilot`（长期系统，不是单次任务） |

## 三、三种任务类型的默认路径

不是每个任务都要走全 9 步。先判类型，再裁剪：

**A. 完整新需求**（从零做一个功能）
```
req-breakdown → （code-explore 看现有代码）→ 编码 skill → test-executor → ai-delivery-gate → 文档
```

**B. 接手改需求**（在已有项目上改）
```
repo-governance（确认分支状态）→ code-explore → AI-PKS 对齐 → 编码 → test-executor → ai-delivery-gate
```

**C. 小改动 / 修 bug**（单点、明确）
```
直接编码 或 debug-escalation → 验证 → （涉及交付时）ai-delivery-gate
```
C 类不要走全流程——流程是为复杂度服务的，小改动套全流程是浪费。

## 四、调度铁律

1. **先判阶段，再调 skill** —— 不要一上来就写代码。至少确认"需求清不清楚、是这个项目吗、现在在哪一步"。
2. **一次聚焦当前阶段** —— 不要同时展开所有阶段的 skill，按当前阶段调，做完再进下一阶段。
3. **写审必分离** —— 任何"写完准备交付"都必须过 `ai-delivery-gate`，这是不可跳过的关口。
4. **不重复造轮子** —— 已有 skill 能做的直接调，不要在总调度里重述它的内容。
5. **卡住就问人** —— 需求有歧义、要产品取舍、涉及数据/资金/权限，停下来问用户，不要让子 agent 替用户拍板。
6. **用户指定了就直接用** —— 用户明确说"用 vibe-learning 给我讲"，直接调，不要再用本 skill 二次判断。

## 五、上下文与知识的自动维护

有两个 skill 是"每次都该顺手做"的横切动作，不占独立阶段：

- `全自动项目架构同步 Skill`：新对话开始、代码改动后，同步项目架构认知。
- `智能开发日志同步 Skill`：写代码/改代码时，同步开发日志。

调度任何编码任务时，默认带上这两个（除非用户明确跳过）。

## 六、调度输出格式

判断完给用户一个简短说明，让他知道你要干什么：

```
【任务类型】完整新需求 / 接手改需求 / 小改动
【当前阶段】需求 / 理解 / 编码 / ...
【将调用】skill1 → skill2 → skill3（简要说每个干什么）
【下一步】<现在要做什么，需要用户确认的点>
```

这一步的价值：用户对流程有掌控感，也知道你在哪个环节，跑偏时能及时纠正。

## 七、skill 库全景（34 个自建 skill）

供调度时参考，按功能分组：

**调度（1）**：`dev-orchestrator`（本 skill）
**需求与上下文（5）**：`tech-intent-translator`、`req-breakdown`、`AI-PKS`、`全自动项目架构同步`、`智能开发日志同步`
**理解项目（2）**：`orange`、`code-explore`
**编码实现（7）**：`codewriteskill`、`backend-coding`、`frontend-design`、`frontend-style-kit`、`design-taste-frontend`、`vue3-precision-frontend`、`agent-delegate`
**调试与审查（3）**：`debug-escalation`、`ai-delivery-gate`、`test-ops-handbook`
**测试（1）**：`test-executor`
**文档（2）**：`项目文档说明书skill`、`project-architecture-narrative`
**治理（1）**：`repo-governance`
**元层 协作系统（1）**：`agent-autopilot`
**提示词工艺（1）**：`prompt-craft`
**学习（3）**：`vibe-learning`、`ai-tutor-system`、`auto-tutorial-generator`
**浏览器（1）**：`ego-lite__skillhub`
**内容运营（6）**：`xhs-digital-product-launch`、`xiaohongshu-cover`、`xiaohongshu-crawler`、`xiaohongshu-dailytop`、`xiaohongshu-weeklytop`、`bedtime-healing-story`

进入开发工作流的是前 8 组（22 个）；元层两个按需用于"建立长期协作系统"和"提示词写不好"；学习组按需旁路调用；内容运营组与开发无关，不进调度链。
