"""统一配置管理（相当于前端里的 env + Zod 校验）。

使用 pydantic-settings 自动读取 `.env` 与环境变量：
- 当 `MOCK_LLM=1` 或未配置 `LLM_API_KEY` 时，自动进入 Mock 模式，零成本跑通全部练习。
- 配置好 Google AI Studio API Key 并将 `MOCK_LLM=0` 后，无需改业务代码即可切到真实模型。
"""

from functools import lru_cache

from openai import OpenAI
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_api_key: str = ""
    llm_model: str = "gemini-3.8-flash"
    mock_llm: bool = True

    @property
    def use_mock(self) -> bool:
        """显式开启 mock，或者还没填 API Key 时，均回退到 mock 模式。"""
        return self.mock_llm or not self.llm_api_key.strip()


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
    )
