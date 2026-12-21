"""统一配置管理与主备模型自动 Fallback（相当于前端里的 env + Zod 校验 + 请求容错层）。

使用 pydantic-settings 自动读取 `.env` 与环境变量：
- 当 `MOCK_LLM=1` 或未配置 `LLM_API_KEY` 时，自动进入 Mock 模式，零成本跑通全部练习。
- 配置好 Google AI Studio API Key 并将 `MOCK_LLM=0` 后，无需改业务代码即可切到真实模型。
- 当主模型遇到 503 过载、429 限流或连接抖动时，`call_with_model_fallback` 会自动切换到备用模型。
"""

from collections.abc import Callable
from functools import lru_cache
from typing import TypeVar

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

T = TypeVar("T")

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_api_key: str = ""
    llm_model: str = "gemini-3.5-flash-lite"
    llm_fallback_models: str = "gemini-3.1-flash-lite,gemini-4-hydrogen,gemini-3.8-flash"
    llm_timeout_seconds: float = 45.0
    llm_max_retries: int = 1
    mock_llm: bool = True

    @property
    def use_mock(self) -> bool:
        """显式开启 mock，或者还没填 API Key 时，均回退到 mock 模式。"""
        return self.mock_llm or not self.llm_api_key.strip()

    @property
    def model_candidates(self) -> list[str]:
        """按优先级返回去重后的主备模型列表。"""
        raw = [self.llm_model, *self.llm_fallback_models.split(",")]
        seen: set[str] = set()
        candidates: list[str] = []
        for item in raw:
            name = item.strip()
            if name and name not in seen:
                seen.add(name)
                candidates.append(name)
        return candidates


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def create_openai_client(settings: Settings | None = None) -> OpenAI:
    """创建兼容 Google AI Studio / OpenAI / Groq / OpenRouter / Ollama 的统一客户端。"""
    cfg = settings or get_settings()
    if cfg.use_mock:
        raise RuntimeError(
            "当前处于 MOCK_LLM 模式或缺少 LLM_API_KEY。请在 .env 中填入 Key 并设置 MOCK_LLM=0。"
        )
    return OpenAI(
        base_url=cfg.llm_base_url,
        api_key=cfg.llm_api_key,
        timeout=cfg.llm_timeout_seconds,
        max_retries=cfg.llm_max_retries,
    )


def is_retryable_model_error(exc: Exception) -> bool:
    """判断是否属于值得切换备用模型的瞬时故障（而非 Key 错误或参数错误）。"""
    if isinstance(exc, (APIConnectionError, APITimeoutError, RateLimitError, InternalServerError)):
        return True
    if isinstance(exc, APIStatusError) and exc.status_code in RETRYABLE_STATUS_CODES:
        return True
    return False


def call_with_model_fallback(
    fn: Callable[[str], T],
    settings: Settings | None = None,
    *,
    on_fallback: Callable[[str, Exception, str], None] | None = None,
) -> tuple[str, T]:
    """按优先级依次尝试主备模型，返回 `(实际成功的模型名, 调用结果)`。

    非瞬时错误（如 401 Key 无效、400 Schema 错误）会立刻抛出，避免无意义重试。
    """
    cfg = settings or get_settings()
    candidates = cfg.model_candidates
    if not candidates:
        raise ValueError("未配置任何可用模型（LLM_MODEL / LLM_FALLBACK_MODELS 为空）。")

    last_error: Exception | None = None
    for idx, model_name in enumerate(candidates):
        try:
            return model_name, fn(model_name)
        except Exception as exc:
            if not is_retryable_model_error(exc) or idx == len(candidates) - 1:
                raise
            last_error = exc
            next_model = candidates[idx + 1]
            if on_fallback is not None:
                on_fallback(model_name, exc, next_model)
            else:
                status = getattr(exc, "status_code", "")
                detail = f"{type(exc).__name__} {status}".strip()
                print(f"[Fallback] {model_name} 失败 ({detail})，自动切换 -> {next_model}")

    assert last_error is not None
    raise last_error
