# 03 · Agent / LLM 测试：非确定性时代怎么测

> 痛点：你给 Agent 加了新工具，本地试了 3 次都好，上线后用户一用就乱调工具 / 答非所问。传统单测"精确匹配输出"对 LLM 完全失效——同一 prompt 两次结果都不一样。Agent 测试的核心是：**不要断言字面，要断言结构与约束；用黄金集 + 评测指标代替逐字比对。**

---

## 一、为什么普通测试不够

| 传统单测 | Agent 测试 |
|---|---|
| 输出确定，可 `==` 比对 | 输出随机，必须"软断言" |
| 关注返回值 | 还要关注**决策过程**（调了哪个工具、顺序对不对） |
| 失败＝bug | "失败"可能是模型波动，要阈值化 |

---

## 二、四类必须测的东西

### 1. 结构化约束（最确定，先测这个）
Agent 最终要产出 JSON / 要调用特定工具——这些是可断言的。

```python
def test_agent_calls_search_tool():
    result = run_agent("北京今天天气怎么样")
    # 不测它说了啥，测它"有没有调对工具"
    assert "weather_search" in result.tool_calls
    assert result.tool_calls["weather_search"]["city"] == "北京"
```

### 2. 输出格式 / Schema 校验
用 JSON Schema / Pydantic 校验，而不是比字面。

```python
from pydantic import BaseModel, ValidationError
def test_output_schema():
    out = run_agent("总结这段订单")  # 期望返回 OrderSummary
    try:
        OrderSummary.model_validate(out.structured)   # 合法即通过
    except ValidationError:
        pytest.fail("输出不符合约定结构")
```

### 3. 黄金数据集（Golden Set）+ 评分
准备一批"输入 → 期望性质"的样例，跑完用指标评分，允许一定波动。

```python
GOLDEN = [
    {"input": "帮我订后天上海到北京的机票", "expect": {"tool": "flight_book", "to": "北京"}},
    {"input": "查一下余额", "expect": {"tool": "account_balance"}},
]
def test_golden_pass_rate():
    passed = sum(1 for g in GOLDEN if match(run_agent(g["input"]), g["expect"]))
    rate = passed / len(GOLDEN)
    assert rate >= 0.9, f"黄金集通过率 {rate} 低于 0.9"   # 阈值化，容忍波动
```

### 4. LLM-as-Judge（评"质量"而非"对错"）
让另一个模型当评委，给回答打分（相关性、是否幻觉、是否安全）。

```python
def test_no_hallucination():
    ans = run_agent("你们公司退款政策是？")
    score = judge("回答是否基于给定知识库、无编造？", ans, scale=1_5)
    assert score >= 4
```
> 工具：**DeepEval**、**Ragas**（RAG 评测）、**PromptFoo**（prompt/模型对比 A/B）、**LangSmith** / **Langfuse**（轨迹记录+评测）。别自己造轮子，先用现成的。

---

## 三、回归：把"评测"固化成 CI 门禁

Agent 最怕"改 prompt 修好 A 搞坏 B"。做法：
1. 维护一份 `golden_set.jsonl`（几十到几百条，覆盖核心场景+历史出过错的 case）。
2. CI 里跑评测，输出 `pass_rate`、`avg_judge_score`。
3. 设阈值（如 `pass_rate ≥ 0.9`），低于就阻断合并。
4. 每次 prompt/模型变更都更新基线，**新出现的失败 case 补回 golden set**——这就是 Agent 的"测试驱动"。

> **踩坑**：golden set 太小（<20 条）没统计意义；太大 CI 跑不起（LLM 调用贵又慢）→ 拆"快评测（小集，每次 push 跑）"+"全量评测（每晚/发布前跑）"。

---

## 四、成本与延迟预算（传统测试没有的维度）

Agent 测试要顺带盯两个生产指标：
- **成本**：单轮平均 token / 钱，新版本不能悄悄翻倍。
- **延迟**：p95 响应时间，加新工具不能让首响超过用户耐心。

```python
def test_latency_budget():
    t0 = time.time(); run_agent("帮我写周报")
    assert time.time() - t0 < 8.0   # 8 秒预算
```

---

## 五、工程深度：Agent 为什么必须可观测才能测

Agent 的"测试"很大程度依赖**轨迹回放**：记录每次调用的 prompt、工具、模型输出，出事才能复盘"它第几步开始跑偏"。这就是为什么 Agent 项目一定要接 LangSmith / Langfuse 这类追踪（见 `08-observability.md` 的链路追踪）。没有轨迹，Agent 的 bug 永远是无法复现的黑盒——你只能说"它有时候不对"，没法修。
