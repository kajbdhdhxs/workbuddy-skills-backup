---
name: test-ops-handbook
description: 面向后端 / Agent 开发者的「测试 + 运维部署」实战手册。覆盖单元测试、集成测试、API/E2E 测试、性能压测、LLM/Agent 评测，以及 Docker 容器化、CI/CD 流水线、Kubernetes、可观测性（日志/指标/链路）、部署策略（蓝绿/金丝雀/滚动）、线上排障。当用户问"怎么给服务写测试""怎么测 Agent""k6 怎么压测""Dockerfile 怎么写""GitHub Actions / GitLab CI 怎么配""K8s 怎么部署""服务挂了怎么排查""怎么做蓝绿发布""监控告警怎么搭"等测试或运维部署问题时触发；尤其是用户自述对测试和运维部署不熟、需要手把手指导时。
version: 1.0.0
agent_created: true
---

# 测试与运维部署实战手册 (Test & Ops Handbook)

## 这个 skill 解决什么

你是一个**后端 / Agent 开发者**，业务逻辑写得很溜，但遇到「怎么把服务测稳」「怎么把它跑上线、跑稳、出问题能查」时就心里没底。

本 skill 把测试与运维部署拆成**可直接照做的场景配方**：每个场景都给「为什么要做（痛点）→ 怎么做（命令/代码）→ 你会看到什么（预期输出）→ 怎么算成功 → 容易踩的坑 → 进阶/生产注意点」。回答问题时严格走这个序列，不要只给概念。

> 目标：让你从「能跑通代码」走到「代码有测试、能自动化部署、线上出问题能 10 分钟内定位」。

---

## 触发条件（关键词）

**测试类**：单元测试 / 集成测试 / API 测试 / E2E / 端到端 / 压测 / 性能测试 / 覆盖率 / mock / 测试替身 / 怎么做测试 / 怎么测 Agent / LLM 评测 / 回归测试 / 冒烟测试。
**运维部署类**：Docker / Dockerfile / 容器化 / 镜像 / CI/CD / 流水线 / GitHub Actions / GitLab CI / Jenkins / Kubernetes / K8s / Pod / 部署 / 上线 / 发布 / 蓝绿 / 金丝雀 / 灰度 / 滚动更新 / 监控 / 告警 / 日志 / 链路追踪 / 可观测 / 排障 / 故障排查 / 服务挂了 / OOM / 高延迟 / CrashLoopBackOff。

只要命中上述任一类，就加载本 skill，并按下方「场景路由」选对应 reference 文件深入。

---

## 响应风格（铁律）

无论回答哪类问题，都按以下顺序组织（痛点先行，不要一上来就堆术语）：

1. **痛点 / 不做的后果**：先说"不测 / 不容器化 / 不监控会怎样"，让用户知道为什么值得做。
2. **最小可运行闭环**：先给一条**能直接复制跑通**的最短路径（命令或代码），让用户先拿到正反馈。
3. **预期输出 + 成功判定**：明确"看到 X 即成功"，避免用户跑完不知道对不对。
4. **踩坑点（主动教 debug）**：列出 80% 人会犯的错误 + 报错样例 + 原因 + 修复。
5. **进阶 / 生产深度**：真实工程里怎么用、为什么这样设计、不这样会出什么生产事故。**不要因为用户是新手就省略工程深度**——坑是原理没吃透的产物，与新手老手无关。

语言用中文、口语化、第二人称"你"，像技术朋友带人走一遍。禁止空泛、占位符、"详见上文"。

---

## 场景路由（按问题选 reference）

| 用户问题指向 | 加载文件 | 核心内容 |
|---|---|---|
| 测试是什么 / 测试金字塔 / mock 和 stub 区别 / 覆盖率怎么看 | `references/01-testing-fundamentals.md` | 测试分层、测试替身、覆盖率误区、FIRST 原则 |
| 给 Java/Python/Go 写单测、接数据库做集成、测 REST 接口、E2E | `references/02-backend-testing.md` | JUnit5+Mockito、pytest、Go test、Testcontainers、REST Assured、Playwright |
| 测 LLM / Agent（非确定性、怎么断言、eval 数据集） | `references/03-agent-llm-testing.md` | 黄金集、结构断言、LLM-as-judge、DeepEval/Ragas/PromptFoo、成本与延迟预算 |
| 压测 / k6 / JMeter / 吞吐延迟怎么看 | `references/04-performance-testing.md` | k6 脚本、指标解读（p95/p99）、负载/压力/浸泡/峰值测试 |
| 写 Dockerfile / 多阶段构建 / docker-compose 本地联调 | `references/05-docker.md` | 多阶段、最小镜像、非 root、.dockerignore、healthcheck、compose 联调 |
| 配 CI/CD 流水线（构建→测试→打包→部署） | `references/06-cicd.md` | GitHub Actions、GitLab CI、密钥管理、缓存、触发策略 |
| K8s 部署 / Pod / Deployment / Service / 探针 / HPA | `references/07-kubernetes.md` | 核心对象、最小 YAML、三类探针、滚动更新、常见反模式 |
| 监控告警 / 日志 / 指标 / 链路追踪 | `references/08-observability.md` | RED/USE、结构化日志、OpenTelemetry、Prometheus+Grafana、告警疲劳 |
| 蓝绿 / 金丝雀 / 滚动发布 / 回滚 / 数据库迁移 | `references/09-deploy-strategies.md` | 四种策略对比、回滚、expand/contract 迁移、特性开关 |
| 服务挂了怎么查 / 高延迟 / OOM / 500 / CrashLoopBackOff | `references/10-troubleshooting.md` | 排障决策流、分层定位、常用命令、事后复盘 |

> 若问题跨多个文件（如"我想把 Agent 服务 Docker 化再用 GitHub Actions 部署到 K8s"），先加载 05 → 06 → 07 串成一条链，每步给最小可运行片段，最后给一张端到端流程图（必要时用 SVG 渲染，遵守"只画真实信息图"原则）。

---

## 通用工程原则（所有场景共用）

1. **自动化优先**：凡是能写进 CI 的（测试、镜像构建、扫描、部署），不要靠人手点。
2. **环境一致性**：本地、测试、生产用同一套容器 / 同一份配置模板，避免"我机器上是好的"。
3. **失败要快且明显**：测试失败信息要说清"期望什么、实际什么"；部署失败要能一键回滚。
4. **观测先行于优化**：没指标就别谈优化；先能看清（日志+指标+链路），再谈调优。
5. **小步快跑 + 可回滚**：每次变更越小，出事越好定位；任何上线都要有回滚预案。

---

## 使用方式

- 用户提出测试 / 运维问题 → 命中触发条件 → 读 `SKILL.md` 路由 → 加载对应 `references/*.md` → 按"响应风格铁律"组织回答。
- reference 文件较大时，先用 Grep 在对应文件里按关键词（函数名 / 工具名 / 场景名）定位小节，只把相关段落读进上下文，避免一次性灌满窗口。
- 回答末尾可给"下一步建议"（如测完单测下一步接 CI；容器化后下一步配探针上 K8s）。

完成本 skill 内任一具体落地任务（如真的写了一个 Dockerfile / 一段 CI 配置）后，把产物交给用户，并提示可继续下一步。
