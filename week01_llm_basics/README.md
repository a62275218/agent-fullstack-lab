# Week 1：Python 极速切换 + 裸调 LLM API（无框架）

> 本周只做一件事：**在引入任何 Agent 框架前，亲手把 LLM 的三大核心能力跑通**——Streaming、Structured Outputs、Function Calling 循环。

## TS / 前端开发者速查对照

| 前端 / TypeScript | 本周用到的 Python |
| :--- | :--- |
| `pnpm install` / `pnpm run` | `uv sync` / `uv run ...` |
| `Zod schema` | `Pydantic v2 BaseModel` |
| `env.ts` + schema 校验 | `pydantic-settings`（见 `src/agent_lab/config.py`） |
| `async generator` / `ReadableStream` | `Iterator[str]` + `yield`（`01_hello_stream.py`） |
| `eslint` / `prettier` | `ruff check .` / `ruff format .` |
| `vitest` | `pytest` |

## 3 个练习怎么玩

```bash
# 练习 01：流式输出 + 查看模型列表
uv run python -m week01_llm_basics.01_hello_stream "给我 3 个学 LangGraph 的建议"
uv run python -m week01_llm_basics.01_hello_stream --list-models

# 练习 02：Structured Output（强制输出强类型 TaskPlan）
uv run python -m week01_llm_basics.02_structured_output "做一个带代码 Diff 审批的 PR 助手"

# 练习 03：零框架手写 ReAct / Function Calling 循环
uv run python -m week01_llm_basics.03_manual_react_loop "查一下北京和深圳气温差多少度？"
```

## 本周自测清单（加分挑战）

- [ ] 读懂 `03_manual_react_loop.py` 中 `messages` 列表在每一步的变化（`user` → `assistant(tool_calls)` → `tool` → `assistant(final)`）
- [ ] **动手改 1**：在 `02_structured_output.py` 里给 `SubTask` 新增一个 `risk_level: Literal["low", "medium", "high"]` 字段并跑通
- [ ] **动手改 2**：在 `03_manual_react_loop.py` 里新增第 3 个本地工具（例如 `convert_currency` 或 `word_count`），写好 JSON Schema 并注册进 `TOOL_REGISTRY`
- [ ] **动手改 3**：填入你的 Google AI Studio 免费 Key，把 `MOCK_LLM=0`，观察真实模型是如何自主决定调用哪个工具、传什么参数的
