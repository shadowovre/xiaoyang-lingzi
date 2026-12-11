"""语音合成 TTS：edge-tts（微软在线神经网络音色）+ 本地文件缓存。

前端在 /api/voice/tts 不可用时（如考场断网）会自动降级为浏览器 speechSynthesis。
"""
from __future__ import annotations

import asyncio
import hashlib
import re

from app.core.config import AUDIO_DIR, settings

_MD_RE = re.compile(r"[*#`>_~\[\]()]|\s{2,}")


class TTSError(Exception):
    pass


def clean_text(text: str) -> str:
    """去掉 Markdown 符号，保留适合朗读的纯文本。"""
    text = _MD_RE.sub(" ", text or "")
    return re.sub(r"\s+", " ", text).strip()[:1000]


async def synthesize(text: str, voice: str | None = None, rate: str | None = None) -> dict:
    text = clean_text(text)
    if not text:
        raise TTSError("文本为空")
    voice = voice or settings.tts_voice
    rate = rate or settings.tts_rate
    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:20]
    path = AUDIO_DIR / f"{key}.mp3"
    cached = path.exists() and path.stat().st_size > 0
    if not cached:
        try:
            import edge_tts

            communicate = edge_tts.Communicate(text, voice, rate=rate)
            await asyncio.wait_for(communicate.save(str(path)), timeout=20)
        except Exception as exc:  # 网络不可用 / 服务变更
            if path.exists():
                path.unlink(missing_ok=True)
            raise TTSError(f"语音合成失败：{exc}") from exc
    return {"audio_url": f"/audio/{key}.mp3", "engine": "edge-tts", "cached": cached}