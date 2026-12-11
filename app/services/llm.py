"""大模型对接层：OpenAI 兼容协议（阿里云百炼 / DeepSeek / 智谱 / Ollama 均可）。

- 统一流式输出：stream_chat 逐个 token 产出，同时聚合 tool_calls；
- 未配置 LLM_API_KEY 时 is_mock=True，由 mock_brain 提供确定性演示响应；
- 所有异常统一包装为 LLMError，由 API 层转为友好提示。
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from app.core.config import settings


class LLMError(Exception):
    pass


class LLMClient:
    def __init__(self) -> None:
        self._client: Any = None

    @property
    def is_mock(self) -> bool:
        return not settings.llm_enabled

    @property
    def client(self) -> Any:
        if self._client is None:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url,
                timeout=settings.llm_timeout,
                max_retries=1,
            )
        return self._client

    async def stream_chat(
        self, messages: list[dict], tools: list[dict] | None = None, temperature: float = 0.3
    ) -> AsyncIterator[dict]:
        """产出事件：{"type":"token","content":str} / {"type":"tool_calls","calls":[...]} / {"type":"done"}"""
        if self.is_mock:
            raise LLMError("演示模式不调用真实大模型")
        try:
            from openai import NOT_GIVEN

            stream = await self.client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                tools=tools or NOT_GIVEN,
                tool_choice="auto" if tools else NOT_GIVEN,
                temperature=temperature,
                stream=True,
            )
            calls: dict[int, dict] = {}
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    yield {"type": "token", "content": delta.content}
                for tc in delta.tool_calls or []:
                    slot = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                    if tc.id:
                        slot["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            slot["name"] += tc.function.name
                        if tc.function.arguments:
                            slot["arguments"] += tc.function.arguments
            if calls:
                yield {"type": "tool_calls", "calls": [calls[i] for i in sorted(calls)]}
            yield {"type": "done"}
        except Exception as exc:
            raise LLMError(f"大模型调用失败：{exc}") from exc

    async def complete(self, messages: list[dict], temperature: float = 0.2, max_tokens: int = 800) -> str:
        if self.is_mock:
            raise LLMError("演示模式不调用真实大模型")
        try:
            resp = await self.client.chat.completions.create(
                model=settings.llm_model, messages=messages, temperature=temperature, max_tokens=max_tokens
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception as exc:
            raise LLMError(f"大模型调用失败：{exc}") from exc

    async def analyze_image(self, image_b64: str, mime: str, prompt: str) -> str:
        """多模态视觉理解：图片以 data URL 传入视觉模型，要求返回 JSON 文本。"""
        if self.is_mock:
            raise LLMError("演示模式不调用真实视觉模型")
        try:
            resp = await self.client.chat.completions.create(
                model=settings.llm_vision_model,
                temperature=0.1,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_b64}"}},
                        ],
                    }
                ],
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception as exc:
            raise LLMError(f"视觉模型调用失败：{exc}") from exc


def parse_json_block(text: str) -> dict:
    """鲁棒解析模型输出中的 JSON（兼容 ```json 代码块与前后解释文字）。"""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.split("\n", 1)[-1] if "\n" in text else text
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("未找到 JSON 对象")
    return json.loads(text[start : end + 1])


llm = LLMClient()