---
slug: ego-lite
version: 1.0.0
displayName: Ego Lite AI浏览器
summary: 为AI Agent设计的并行浏览器，零成本零配置，Agent在独立空间中运行
description: The fastest browser for AI agents to run browser automation, built for sharing your logged-in browser state with your AI agents without disturbing you. Zero cost, zero config. Agents multitask in isolated Spaces.
tags: [browser, ai-agent, automation, macos]
license: MIT
---

# EgoLite

> 来源: https://github.com/citrolabs/ego-lite | 马维斯化技能

## 概述

ego lite 是专为 AI Agent 设计的浏览器。你浏览你的标签页，Agent 在其独立的 Space 中并行运行多任务。无需额外设置，Agent 能直接继承你的 Chrome 登录态。

## 核心特性

| 特性 | 说明 |
|------|------|
| **Code base, not CLI base** | 能力通过 JavaScript 函数暴露给 Agent，复杂工作流比 CLI 方式快 2.5× |
| **Agent 独立 Space** | 每个 Agent 拥有完全隔离的 Space，互不干扰 |
| **并行多任务** | 多个 Agent 在多个 Space 中同时运行不同任务 |
| **最强页面快照** | 内核级定制，可靠处理深层 iframe 等棘手场景 |
| **任意 Agent 可驱动** | 通过 ego-browser skill 接入 Claude Code / Codex / Cursor 等 |
| **体验积累** | 每次成功操作蒸馏为可复用工具（即将上线） |

## 对比竞品

| 能力 | ego lite | Browser-Use | agent-browser | ChatGPT Atlas |
|------|----------|-------------|---------------|--------------|
| 并行多任务 | ✓ | — | — | — |
| 复用 Chrome 数据 | ✓ | — | — | ✓ |
| 同浏览器独立空间 | ✓ | — | — | — |
| 无登录摩擦 | ✓ | — | — | ✓ |
| 免费 | ✓ | ✓ | ✓ | — |

## 安装

```
npx skills add citrolabs/ego-lite
```

或直接下载 macOS 应用。Agent 首次运行浏览器任务时引导安装应用，选择迁移 Chrome 数据即可继承登录态。
