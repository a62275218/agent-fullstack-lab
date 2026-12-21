"""练习 01：最简对话 + 流式输出（Streaming）+ 查看可用模型列表。

前端心智映射：
- `stream=True` 返回的迭代器，等价于你在浏览器里用 `for await` 消费 SSE / ReadableStream。
- 运行 `uv run python -m week01_llm_basics.01_hello_stream --list-models` 可查看你的
  Google AI Studio Key 当前可用的真实模型 ID。
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Iterator

from agent_lab.config import (
    Settings,
    call_with_model_fallback,
    create_openai_client,
    get_settings,
)


def stream_reply(
    prompt: str,
    settings: Settings | None = None,
    *,
    delay_seconds: float = 0.03,
) -> Iterator[str]:
    """逐块产出模型回复文本（chunk generator）。"""
    cfg = settings or get_settings()

    if cfg.use_mock:
        mock_text = (
            f"[MOCK MODE | model={cfg.llm_model}]\n"
            f"你问了：「{prompt}」\n"
            "流式输出（Streaming）的本质是后端把 LLM 逐 token 吐出的内容实时推送给前端，"
            "就像你以前处理 SSE / EventSource 一样。"
            "拿到 Google AI Studio API Key 后，把 .env 里的 MOCK_LLM 设为 0 即可切到真实 Gemini。"
        )
        # 模拟 token 级别的 chunk 流
        for ch in mock_text:
            yield ch
            if delay_seconds > 0:
                time.sleep(delay_seconds)
        return

    client = create_openai_client(cfg)

    def _open_stream(model_name: str):
        return client.chat.completions.create(
            model=model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是一位简洁、务实的 AI Agent 工程导师，用中文回答。",
                },
                {"role": "user", "content": prompt},
            ],
            stream=True,
        )

    used_model, stream = call_with_model_fallback(_open_stream, cfg)
    if used_model != cfg.llm_model:
        print(f"[使用备用模型: {used_model}]")
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def list_available_models(settings: Settings | None = None) -> list[str]:
    """列出当前端点可用的模型 ID（防止抄到已下线的旧模型名）。"""
    cfg = settings or get_settings()
    if cfg.use_mock:
        return [cfg.llm_model, "gemini-4-hydrogen", "gemini-3.8-flash"]
    client = create_openai_client(cfg)
    return sorted(model.id for model in client.models.list().data)


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 1 - 01: 流式对话入门")
    parser.add_argument(
        "prompt",
        nargs="?",
        default="用一句话解释资深前端开发者转 AI Agent 的最大优势。",
        help="发送给模型的提示词",
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        help="列出当前 API 端点可用的模型 ID",
    )
    args = parser.parse_args()

    cfg = get_settings()
    if args.list_models:
        print(f"Base URL: {cfg.llm_base_url} (mock={cfg.use_mock})")
        for model_id in list_available_models(cfg):
            print(f"  - {model_id}")
        return

    print(f"=== Week 1 / 01_hello_stream (mock={cfg.use_mock}, model={cfg.llm_model}) ===")
    for token in stream_reply(args.prompt, cfg):
        print(token, end="", flush=True)
    print("\n=== [DONE] ===")


if __name__ == "__main__":
    main()
