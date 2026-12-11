"""对话接口：SSE 流式对话、普通对话、历史记录、WebSocket 实时提醒。"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.api.deps import get_current_user, get_owned_medicine
from app.core.database import engine, get_session
from app.core.security import decode_access_token
from app.models import ChatMessage, Medicine, User
from app.schemas import ChatRequest, ChatResponse
from app.services import agent, tts
from app.services.vision import _expiry_warnings as expiry_warnings
from app.services.ws import manager

router = APIRouter(tags=["智能体对话"])


def _build_ctx(session: Session, user_id: int, image_id: int | None) -> dict:
    ctx: dict = {}
    if image_id:
        med: Medicine = get_owned_medicine(session, user_id, image_id)
        ctx["image"] = med
        ctx["image_warnings"] = expiry_warnings(med.expiry_date)
    return ctx


@router.post("/api/chat", response_model=ChatResponse, summary="智能体对话（非流式）")
async def chat(body: ChatRequest, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> ChatResponse:
    ctx = _build_ctx(session, user.id, body.image_id)
    result = await agent.run_agent(session, user.id, body.message, body.session_id, ctx)
    audio_url = None
    if body.speak and result["reply"]:
        try:
            audio_url = (await tts.synthesize(result["reply"]))["audio_url"]
        except tts.TTSError:
            audio_url = None
    return ChatResponse(
        reply=result["reply"], session_id=body.session_id, mode=result["mode"], tool_trace=result["trace"], audio_url=audio_url
    )


@router.post("/api/chat/stream", summary="智能体对话（SSE 流式，含工具调用事件）")
async def chat_stream(body: ChatRequest, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> StreamingResponse:
    ctx = _build_ctx(session, user.id, body.image_id)  # 在依赖会话内完成校验并加载 ORM 对象

    async def event_gen() -> AsyncIterator[str]:
        with Session(engine) as own_session:
            try:
                async for ev in agent.run_agent_stream(own_session, user.id, body.message, body.session_id, ctx):
                    if ev["type"] == "done" and body.speak and ev.get("reply"):
                        try:
                            ev["audio_url"] = (await tts.synthesize(ev["reply"]))["audio_url"]
                        except tts.TTSError:
                            ev["audio_url"] = None
                    yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
            except Exception as exc:  # 流式响应已开始，只能用事件通知前端
                yield f"data: {json.dumps({'type': 'error', 'message': f'服务异常：{exc}'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@router.get("/api/chat/history", summary="对话历史")
def chat_history(
    session_id: str = Query(default="default"), limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user), session: Session = Depends(get_session),
):
    rows = session.exec(
        select(ChatMessage)
        .where(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())  # type: ignore[union-attr]
        .limit(limit)
    ).all()
    return [
        {"id": r.id, "role": r.role, "content": r.content, "created_at": r.created_at.isoformat(timespec="seconds")}
        for r in reversed(rows)
    ]


@router.websocket("/api/ws/notifications")
async def ws_notifications(ws: WebSocket, token: str = Query(default="")):
    """WebSocket 实时通知：服药提醒 / 漏服告警。认证通过 JWT query 参数传递。"""
    payload = decode_access_token(token)
    if not payload:
        await ws.close(code=1008)
        return
    user_id = int(payload["sub"])
    await manager.connect(user_id, ws)
    try:
        await ws.send_json({"type": "connected", "text": "实时提醒通道已连接"})
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(user_id, ws)
    except Exception:
        manager.disconnect(user_id, ws)