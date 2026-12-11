"""语音识别 ASR：三级方案，按可用性自动选择。

1. 云端 OpenAI 兼容转写接口（配置 ASR_API_KEY 时，如阿里云百炼 qwen-audio-asr / paraformer）；
2. 本地 faster-whisper（安装后可用，离线）；
3. 浏览器 Web Speech API（前端默认方案，后端不可用时前端自动降级）。

三条路径共用同一个对话入口 /api/chat，保证语音与对话流程打通。
"""
from __future__ import annotations

from pathlib import Path

from app.core.config import settings


class ASRUnavailable(Exception):
    pass


async def transcribe_cloud(audio_path: Path) -> str:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.asr_api_key, base_url=settings.llm_base_url, timeout=40)
    with audio_path.open("rb") as fh:
        resp = await client.audio.transcriptions.create(model=settings.asr_model, file=fh)
    return (getattr(resp, "text", "") or "").strip()


def transcribe_whisper(audio_path: Path) -> str:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError as exc:
        raise ASRUnavailable("未安装 faster-whisper") from exc
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _info = model.transcribe(str(audio_path), language="zh", vad_filter=True)
    return "".join(seg.text for seg in segments).strip()


async def transcribe(audio_path: Path) -> tuple[str, str]:
    """返回 (识别文本, 引擎名)。全部不可用时抛出 ASRUnavailable。"""
    errors: list[str] = []
    if settings.asr_api_key:
        try:
            text = await transcribe_cloud(audio_path)
            if text:
                return text, f"cloud:{settings.asr_model}"
        except Exception as exc:
            errors.append(f"cloud:{exc}")
    try:
        import asyncio

        text = await asyncio.to_thread(transcribe_whisper, audio_path)
        if text:
            return text, "faster-whisper"
    except ASRUnavailable as exc:
        errors.append(str(exc))
    except Exception as exc:
        errors.append(f"whisper:{exc}")
    raise ASRUnavailable("；".join(errors) or "未配置语音识别服务")