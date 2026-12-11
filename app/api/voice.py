"""语音接口：TTS 朗读合成 + ASR 语音识别。"""
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.deps import get_current_user
from app.core.config import UPLOAD_DIR
from app.models import User
from app.schemas import ASRResponse, TTSRequest, TTSResponse
from app.services import asr, tts

router = APIRouter(prefix="/api/voice", tags=["语音能力"])


@router.post("/tts", response_model=TTSResponse, summary="文本转语音（TTS 朗读）")
async def text_to_speech(body: TTSRequest, _: User = Depends(get_current_user)) -> TTSResponse:
    try:
        return TTSResponse(**await tts.synthesize(body.text, body.voice, body.rate))
    except tts.TTSError as exc:
        raise HTTPException(status_code=503, detail=f"{exc}；前端将自动降级为浏览器朗读") from exc


@router.post("/transcribe", response_model=ASRResponse, summary="语音转文字（ASR）")
async def speech_to_text(
    file: UploadFile = File(..., description="录音文件 webm/wav/mp3/m4a"),
    _: User = Depends(get_current_user),
) -> ASRResponse:
    ext = (file.filename or "audio.webm").rsplit(".", 1)[-1][:5] or "webm"
    path = UPLOAD_DIR / f"asr_{uuid.uuid4().hex[:10]}.{ext}"
    path.write_bytes(await file.read())
    try:
        text, engine = await asr.transcribe(path)
        return ASRResponse(text=text, engine=engine)
    except asr.ASRUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=f"后端语音识别不可用（{exc}）。请使用 Chrome/Edge 浏览器语音输入，或在 .env 配置 ASR_API_KEY / 安装 faster-whisper。",
        ) from exc
    finally:
        path.unlink(missing_ok=True)