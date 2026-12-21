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


def test_model_candidates_dedup_and_order() -> None:
    cfg = Settings(
        llm_model="gemini-3.5-flash-lite",
        llm_fallback_models="gemini-3.1-flash-lite, gemini-3.5-flash-lite, gemini-4-hydrogen, ",
    )
    assert cfg.model_candidates == [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-4-hydrogen",
    ]


def test_model_fallback_recovers_from_503() -> None:
    import httpx2
    from openai import InternalServerError

    from agent_lab.config import call_with_model_fallback

    cfg = Settings(
        llm_model="primary-model",
        llm_fallback_models="backup-model",
    )
    attempts: list[str] = []
    fallbacks: list[tuple[str, str]] = []

    def fake_call(model_name: str) -> str:
        attempts.append(model_name)
        if model_name == "primary-model":
            req = httpx2.Request("POST", "https://example.com/v1/chat/completions")
            resp = httpx2.Response(503, request=req)
            raise InternalServerError("overloaded", response=resp, body=None)
        return f"ok:{model_name}"

    used_model, result = call_with_model_fallback(
        fake_call,
        cfg,
        on_fallback=lambda src, _exc, dst: fallbacks.append((src, dst)),
    )
    assert used_model == "backup-model"
    assert result == "ok:backup-model"
    assert attempts == ["primary-model", "backup-model"]
    assert fallbacks == [("primary-model", "backup-model")]


def test_model_fallback_fails_fast_on_non_retryable() -> None:
    import httpx2
    import pytest
    from openai import AuthenticationError

    from agent_lab.config import call_with_model_fallback

    cfg = Settings(
        llm_model="primary-model",
        llm_fallback_models="backup-model",
    )
    attempts: list[str] = []

    def fake_call(model_name: str) -> str:
        attempts.append(model_name)
        req = httpx2.Request("POST", "https://example.com/v1/chat/completions")
        resp = httpx2.Response(401, request=req)
        raise AuthenticationError("bad key", response=resp, body=None)

    with pytest.raises(AuthenticationError):
        call_with_model_fallback(fake_call, cfg)

    assert attempts == ["primary-model"]
