"""Smoke tests verifying Week 1 exercises run cleanly in MOCK_LLM mode."""

import importlib

from agent_lab.config import Settings

hello_stream = importlib.import_module("week01_llm_basics.01_hello_stream")
structured_output = importlib.import_module("week01_llm_basics.02_structured_output")
manual_react = importlib.import_module("week01_llm_basics.03_manual_react_loop")


def _mock_settings() -> Settings:
    return Settings(mock_llm=True, llm_api_key="")


def test_stream_reply_mock() -> None:
    chunks = list(hello_stream.stream_reply("你好", _mock_settings(), delay_seconds=0))
    text = "".join(chunks)
    assert "MOCK MODE" in text
    assert "你好" in text


def test_structured_output_mock() -> None:
    plan = structured_output.generate_task_plan("测试全栈 SSE 助手", _mock_settings())
    assert plan.goal == "测试全栈 SSE 助手"
    assert len(plan.subtasks) >= 2
    assert sum(t.estimated_hours for t in plan.subtasks) > 0


def test_manual_react_loop_mock() -> None:
    result = manual_react.run_agent(
        "台北和东京温差多少？",
        _mock_settings(),
        verbose=False,
    )
    assert result.steps == 3
    assert [t.name for t in result.traces] == ["get_weather", "get_weather", "calculate"]
    assert "12" in result.traces[-1].result


def test_safe_calculate() -> None:
    assert '"result": 12.0' in manual_react.calculate("22 - 10")
    assert "error" in manual_react.calculate("__import__('os').system('echo hi')")
