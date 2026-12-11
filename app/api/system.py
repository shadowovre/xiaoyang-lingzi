"""系统接口：健康检查、运行统计、决策轨迹、提醒推送测试。"""
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, func, select

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_session
from app.models import AgentTrace, Medicine, MedicationLog, MedicationPlan, User
from app.services import scheduler
from app.services.ws import manager

router = APIRouter(prefix="/api", tags=["系统"])


@router.get("/health", summary="健康检查")
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.version,
        "mode": settings.mode,
        "llm_model": settings.llm_model if settings.llm_enabled else "MockLLM（离线演示）",
        "vision_model": settings.llm_vision_model if settings.llm_enabled else "demo-offline",
        "tts_voice": settings.tts_voice,
    }


@router.get("/system/stats", summary="运行统计与近期工具调用轨迹")
def stats(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> dict:
    def count(model, uid: int) -> int:
        return int(session.exec(select(func.count()).select_from(model).where(model.user_id == uid)).one())

    traces = session.exec(
        select(AgentTrace).where(AgentTrace.user_id == user.id).order_by(AgentTrace.id.desc()).limit(20)  # type: ignore[union-attr]
    ).all()
    return {
        "mode": settings.mode,
        "counts": {
            "medicines": count(Medicine, user.id),
            "plans": count(MedicationPlan, user.id),
            "logs": count(MedicationLog, user.id),
            "traces": count(AgentTrace, user.id),
        },
        "ws_online": manager.online_count(user.id),
        "traces": [
            {"id": t.id, "tool": t.tool_name, "arguments": t.arguments, "result": t.result[:160],
             "created_at": t.created_at.isoformat(timespec="seconds")}
            for t in traces
        ],
    }


@router.post("/reminders/test", summary="立即推送一条服药提醒（演示用）")
async def test_reminder(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> dict:
    return await scheduler.trigger_test_reminder(session, user.id)


@router.get("/traces", summary="工具调用轨迹查询")
def traces(limit: int = Query(default=20, ge=1, le=100), user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> list[dict]:
    rows = session.exec(
        select(AgentTrace).where(AgentTrace.user_id == user.id).order_by(AgentTrace.id.desc()).limit(limit)  # type: ignore[union-attr]
    ).all()
    return [
        {"id": r.id, "tool": r.tool_name, "arguments": r.arguments, "result": r.result,
         "created_at": r.created_at.isoformat(timespec="seconds")}
        for r in rows
    ]