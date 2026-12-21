# agent-fullstack-lab

> 资深前端工程师 → 全栈 AI Agent 工程师（Python + FastAPI + LangGraph + MCP + AG-UI / React）8 周实战训练营。

完整路线图见：[docs/ROADMAP.md](./docs/ROADMAP.md)

## 项目结构

```text
agent-fullstack-lab/
├── docs/ROADMAP.md                 # 8 周定制转型路线图与作品集选题
├── src/agent_lab/config.py         # pydantic-settings 统一配置 + Mock/真实 API 一键切换
├── week01_llm_basics/              # 第 1 周：裸调 LLM API（Streaming / Structured Output / 手写 ReAct 循环）
│   ├── 01_hello_stream.py
│   ├── 02_structured_output.py
│   ├── 03_manual_react_loop.py
│   └── README.md
└── tests/                          # pytest 冒烟测试（默认 Mock 模式零成本可跑）
```

## 快速开始（零成本 Mock 模式，无需 API Key）

前置工具：`uv`（Python 世界的 `pnpm`）

```bash
# 1. 安装依赖并创建虚拟环境
uv sync

# 2. 依次运行第 1 周 3 个练习（默认 MOCK_LLM=1）
uv run python -m week01_llm_basics.01_hello_stream
uv run python -m week01_llm_basics.02_structured_output
uv run python -m week01_llm_basics.03_manual_react_loop

# 3. 跑测试与代码规范检查
uv run pytest
uv run ruff check .
```

## 接入免费 Google AI Studio API（Gemini）

1. 打开 [Google AI Studio](https://aistudio.google.com/) 登录并点击 **Get API key**（免绑卡有免费额度；注意免费层内容可能用于改进产品，**勿发敏感/公司数据**）。
2. 复制环境变量模板（`.env` 已在 `.gitignore` 中，绝不会提交到仓库）：
   ```bash
   cp .env.example .env
   ```
3. 编辑 `.env`：
   ```env
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=你的真实AIza开头的Key
   LLM_MODEL=gemini-3.5-flash-lite
   # 主模型 503 过载 / 429 限流 / 连接抖动时自动按顺序切换备用模型
   LLM_FALLBACK_MODELS=gemini-3.1-flash-lite,gemini-4-hydrogen,gemini-3.8-flash
   MOCK_LLM=0
   ```
4. 验证你的 Key 可用的真实模型列表（如果未来模型 ID 轮换，改 `LLM_MODEL` 即可）：
   ```bash
   uv run python -m week01_llm_basics.01_hello_stream --list-models
   ```
5. 重新运行上面 3 个脚本，体验真实 Gemini 流式输出、强类型 JSON 解析和自主工具调用决策！

## 每周训练进度

- [x] **Week 1**：Python/uv 切换 + 流式对话 + Structured Output + 零框架 ReAct 循环（支持 Mock & Google AI Studio）
- [ ] **Week 2**：FastAPI + SSE 流式协议 + React 工具调用可视化卡片
- [ ] **Week 3**：RAG 混合检索 + 原文引用高亮 + Context Engineering
- [ ] **Week 4**：LangGraph 状态机 + Checkpointer + Human-in-the-Loop 中断审批
- [ ] **Week 5**：自研 Python MCP Server + AG-UI / Generative UI
- [ ] **Week 6**：Langfuse Trace 可观测性 + Guardrails + pytest 自动化 Eval
- [ ] **Week 7**：旗舰全栈作品集冲刺
- [ ] **Week 8**：Docker 部署 + Demo 录制 + README/面试打磨
