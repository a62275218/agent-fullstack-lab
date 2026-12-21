"""练习 03：零框架手写 Function Calling / ReAct 循环（Agent 最核心的 100 行）。

祛魅时刻：所有 Agent 框架（LangGraph / OpenAI Agents SDK / Pydantic AI）底层都在做这件事：
  1. 把工具签名（JSON Schema）连同 messages 发给 LLM
  2. 如果 LLM 返回 `tool_calls` -> 我们在本地执行对应函数
  3. 把函数执行结果作为 `role: "tool"` 消息追加回 `messages`
  4. 再次调用 LLM，直到它不再请求工具（或触发 max_steps 防死循环护栏）

注意：
- 本文件中的 `calculate` 使用安全的 AST 解析求值，**绝不使用**裸 `eval()`。
"""

from __future__ import annotations

import argparse
import ast
import json
import operator
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from agent_lab.config import (
    Settings,
    call_with_model_fallback,
    create_openai_client,
    get_settings,
)

# ---------------------------------------------------------------------------
# 1. 定义本地工具（Tools）与 JSON Schema
# ---------------------------------------------------------------------------

WEATHER_DATA: dict[str, dict[str, Any]] = {
    "taipei": {"city": "台北", "condition": "多云转晴", "temp_c": 22, "humidity": 65},
    "shanghai": {"city": "上海", "condition": "阴", "temp_c": 11, "humidity": 72},
    "tokyo": {"city": "东京", "condition": "晴", "temp_c": 10, "humidity": 48},
    "beijing": {"city": "北京", "condition": "晴", "temp_c": 3, "humidity": 32},
    "shenzhen": {"city": "深圳", "condition": "晴间多云", "temp_c": 23, "humidity": 60},
}

CITY_ALIASES: dict[str, str] = {
    "台北": "taipei",
    "臺北": "taipei",
    "上海": "shanghai",
    "东京": "tokyo",
    "東京": "tokyo",
    "北京": "beijing",
    "深圳": "shenzhen",
}

_SAFE_BIN_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}

_SAFE_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def get_weather(city: str) -> str:
    """查询指定城市的天气（示例本地数据集）。"""
    key = CITY_ALIASES.get(city.strip(), city.strip().lower())
    data = WEATHER_DATA.get(key)
    if not data:
        return json.dumps({"error": f"暂无 {city} 的天气数据"}, ensure_ascii=False)
    return json.dumps(data, ensure_ascii=False)


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BIN_OPS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("指数过大，已拒绝计算")
        return _SAFE_BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY_OPS:
        return _SAFE_UNARY_OPS[type(node.op)](_eval_ast_node(node.operand))
    raise ValueError(f"不支持的表达式节点：{type(node).__name__}")


def calculate(expression: str) -> str:
    """安全计算基础四则运算表达式（基于 AST，避免 eval 安全隐患）。"""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_ast_node(tree.body)
        return json.dumps({"expression": expression, "result": round(result, 4)})
    except Exception as exc:
        return json.dumps({"expression": expression, "error": str(exc)}, ensure_ascii=False)


TOOL_REGISTRY: dict[str, Callable[..., str]] = {
    "get_weather": get_weather,
    "calculate": calculate,
}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市当前天气与气温（摄氏度）",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名，如 台北、上海、东京"}
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "安全计算数学四则运算表达式，如 (22 - 10) * 1.8",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string", "description": "算术表达式字符串"}},
                "required": ["expression"],
            },
        },
    },
]


# ---------------------------------------------------------------------------
# 2. 执行记录结构（方便后续 Week 2 直接序列化推给前端 UI！）
# ---------------------------------------------------------------------------


@dataclass
class ToolTrace:
    step: int
    name: str
    arguments: dict[str, Any]
    result: str


@dataclass
class AgentRunResult:
    answer: str
    steps: int
    traces: list[ToolTrace] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 3. Mock 模型响应（演示完整的 2 轮工具调用循环，无需 API Key）
# ---------------------------------------------------------------------------


def _mock_model_turn(step: int, messages: list[dict[str, Any]]) -> dict[str, Any]:
    if step == 1:
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_weather_1",
                    "type": "function",
                    "function": {"name": "get_weather", "arguments": '{"city": "台北"}'},
                },
                {
                    "id": "call_weather_2",
                    "type": "function",
                    "function": {"name": "get_weather", "arguments": '{"city": "东京"}'},
                },
            ],
        }
    if step == 2:
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_calc_1",
                    "type": "function",
                    "function": {"name": "calculate", "arguments": '{"expression": "22 - 10"}'},
                }
            ],
        }
    # 最后一步：汇总所有 tool 消息返回最终答案
    tool_outputs = [m["content"] for m in messages if m.get("role") == "tool"]
    return {
        "role": "assistant",
        "content": (
            "[MOCK MODE] 已完成 2 轮工具调用：\n"
            "- 台北今天多云转晴 22°C，东京晴 10°C，温差 12°C。\n"
            f"- 原始工具结果条数：{len(tool_outputs)}"
            "（把 .env 的 MOCK_LLM 设为 0 即可由 Gemini 真实决策）"
        ),
        "tool_calls": [],
    }


# ---------------------------------------------------------------------------
# 4. 手写 ReAct / Function Calling 主循环
# ---------------------------------------------------------------------------


def execute_tool(name: str, raw_arguments: str) -> tuple[dict[str, Any], str]:
    try:
        args = json.loads(raw_arguments) if raw_arguments else {}
    except json.JSONDecodeError as exc:
        return {}, json.dumps({"error": f"工具参数 JSON 解析失败: {exc}"}, ensure_ascii=False)

    func = TOOL_REGISTRY.get(name)
    if func is None:
        return args, json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)

    try:
        return args, func(**args)
    except Exception as exc:
        return args, json.dumps({"error": f"工具执行失败: {exc}"}, ensure_ascii=False)


def run_agent(
    user_prompt: str,
    settings: Settings | None = None,
    *,
    max_steps: int = 5,
    verbose: bool = True,
) -> AgentRunResult:
    """运行零框架 ReAct Agent 循环，带 max_steps 防死循环护栏。"""
    cfg = settings or get_settings()
    client = None if cfg.use_mock else create_openai_client(cfg)

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "你是一位严谨的助手。需要事实数据或精确计算时请调用工具，"
                "拿到工具结果后再用简洁中文回答。"
            ),
        },
        {"role": "user", "content": user_prompt},
    ]
    traces: list[ToolTrace] = []

    for step in range(1, max_steps + 1):
        if cfg.use_mock:
            assistant_msg = _mock_model_turn(step, messages)
            content = assistant_msg["content"]
            tool_calls = assistant_msg["tool_calls"]
        else:
            assert client is not None
            used_model, response = call_with_model_fallback(
                lambda model_name: client.chat.completions.create(
                    model=model_name,
                    messages=messages,  # type: ignore[arg-type]
                    tools=TOOL_SCHEMAS,  # type: ignore[arg-type]
                ),
                cfg,
            )
            if verbose and used_model != cfg.llm_model:
                print(f"  [Step {step}] 使用备用模型: {used_model}")
            msg = response.choices[0].message
            content = msg.content or ""
            tool_calls = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in (msg.tool_calls or [])
            ]

        if not tool_calls:
            return AgentRunResult(answer=content, steps=step, traces=traces)

        messages.append({"role": "assistant", "content": content, "tool_calls": tool_calls})

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            raw_args = tc["function"]["arguments"]
            parsed_args, result = execute_tool(fn_name, raw_args)
            traces.append(ToolTrace(step=step, name=fn_name, arguments=parsed_args, result=result))
            if verbose:
                print(f"  [Step {step}] Tool call: {fn_name}({parsed_args}) -> {result}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                }
            )

    return AgentRunResult(
        answer=f"已达到最大推理步数上限（max_steps={max_steps}），安全终止循环。",
        steps=max_steps,
        traces=traces,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 1 - 03: 零框架 Function Calling 循环")
    parser.add_argument(
        "prompt",
        nargs="?",
        default="帮我查一下台北和东京今天的气温，并用计算器算出它们相差多少度。",
        help="提问内容",
    )
    parser.add_argument("--max-steps", type=int, default=5, help="防死循环最大步数")
    args = parser.parse_args()

    cfg = get_settings()
    print(f"=== Week 1 / 03_manual_react_loop (mock={cfg.use_mock}, model={cfg.llm_model}) ===")
    result = run_agent(args.prompt, cfg, max_steps=args.max_steps)
    print(f"\n最终回答（共 {result.steps} 步，调用工具 {len(result.traces)} 次）：")
    print(result.answer)


if __name__ == "__main__":
    main()
