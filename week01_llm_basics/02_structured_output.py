"""练习 02：Structured Outputs（结构化输出）—— 用 Pydantic v2 约束模型返回强类型对象。

前端心智映射：
- `Pydantic BaseModel` ≈ `Zod schema` + `TypeScript type` 的合体。
- 普通 Prompt 要求“请返回 JSON”很容易夹带 ```json 或少字段；
  Structured Outputs 直接把 JSON Schema 下发给 API，并做运行时严格校验。
"""

from __future__ import annotations

import argparse
from typing import Literal

from pydantic import BaseModel, Field

from agent_lab.config import (
    Settings,
    call_with_model_fallback,
    create_openai_client,
    get_settings,
)


class SubTask(BaseModel):
    title: str = Field(description="子任务标题，简洁动词开头")
    owner_layer: Literal["frontend", "backend", "protocol", "eval"] = Field(
        description="主要涉及的技术层"
    )
    estimated_hours: float = Field(gt=0, le=40, description="预计耗时（小时）")


class TaskPlan(BaseModel):
    goal: str = Field(description="一句话概括目标")
    difficulty: Literal["beginner", "intermediate", "advanced"]
    subtasks: list[SubTask] = Field(min_length=2, max_length=6)
    first_step: str = Field(description="今天 30 分钟内能立刻完成的最小动作")


def generate_task_plan(goal: str, settings: Settings | None = None) -> TaskPlan:
    """根据自然语言目标生成强类型 TaskPlan。"""
    cfg = settings or get_settings()

    if cfg.use_mock:
        return TaskPlan(
            goal=goal,
            difficulty="intermediate",
            subtasks=[
                SubTask(
                    title="定义 SSE 事件协议与前端渲染状态",
                    owner_layer="protocol",
                    estimated_hours=1.5,
                ),
                SubTask(
                    title="实现 FastAPI StreamingResponse 接口",
                    owner_layer="backend",
                    estimated_hours=2.0,
                ),
                SubTask(
                    title="实现 React 流式消息与工具调用折叠卡片",
                    owner_layer="frontend",
                    estimated_hours=2.5,
                ),
                SubTask(
                    title="补充断连取消与错误重试测试用例",
                    owner_layer="eval",
                    estimated_hours=1.0,
                ),
            ],
            first_step="先用 Pydantic 写好 StreamEvent 模型并打印生成的 JSON Schema。",
        )

    client = create_openai_client(cfg)
    used_model, completion = call_with_model_fallback(
        lambda model_name: client.chat.completions.parse(
            model=model_name,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是一位擅长全栈 AI Agent 架构的技术规划师，请拆分出可执行的小任务。"
                    ),
                },
                {"role": "user", "content": f"请为以下目标制定执行计划：{goal}"},
            ],
            response_format=TaskPlan,
        ),
        cfg,
    )
    if used_model != cfg.llm_model:
        print(f"[使用备用模型: {used_model}]")
    parsed = completion.choices[0].message.parsed
    if parsed is None:
        raise ValueError("模型未返回符合 TaskPlan Schema 的结构化结果。")
    return parsed


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 1 - 02: Structured Outputs")
    parser.add_argument(
        "goal",
        nargs="?",
        default="构建一个带实时工具调用卡片的全栈 SSE 聊天助手",
        help="需要拆解的目标",
    )
    args = parser.parse_args()

    cfg = get_settings()
    print(f"=== Week 1 / 02_structured_output (mock={cfg.use_mock}, model={cfg.llm_model}) ===")
    plan = generate_task_plan(args.goal, cfg)
    print(plan.model_dump_json(indent=2))
    total_hours = sum(t.estimated_hours for t in plan.subtasks)
    print(f"\n总预计耗时：{total_hours:.1f}h | 子任务数：{len(plan.subtasks)}")


if __name__ == "__main__":
    main()
