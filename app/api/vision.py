"""视觉识别接口：上传药盒图片 -> 多模态识别 -> 结构化入库。"""
import re
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.config import UPLOAD_DIR, settings
from app.core.database import get_session
from app.models import User
from app.schemas import VisionResponse
from app.services.vision import recognize_and_save

router = APIRouter(prefix="/api/vision", tags=["视觉识别"])
ALLOWED = {"image/jpeg", "image/png", "image/webp", "image/bmp"}


@router.post("/recognize", response_model=VisionResponse, summary="药盒拍照识别")
async def recognize(
    file: UploadFile = File(..., description="药盒照片 jpg/png/webp"),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> VisionResponse:
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED:
        raise HTTPException(status_code=415, detail="仅支持 JPG / PNG / WEBP / BMP 图片")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="图片内容为空")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"图片不能超过 {settings.max_upload_mb}MB")
    original = file.filename or "medicine.jpg"
    # 保留原始文件名中的关键词（离线演示识别用），同时避免路径穿越
    safe_stem = re.sub(r"[^\w\u4e00-\u9fff.-]", "_", original.rsplit(".", 1)[0])[:40]
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else "jpg"
    stored = f"{uuid.uuid4().hex[:10]}_{safe_stem}.{ext}"
    (UPLOAD_DIR / stored).write_bytes(data)
    result = await recognize_and_save(
        session, user.id, f"/uploads/{stored}", original, image_bytes=data, mime=mime
    )
    return VisionResponse(**result)