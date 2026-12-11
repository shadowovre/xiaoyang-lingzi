"""定时任务：APScheduler 周期扫描服药计划 -> 生成提醒 -> WebSocket 实时推送 -> 超时标记漏服并通知家属。"""
from __future__ import annotations

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlmodel import Session, select

from app.core.config import settings
from app.core.database import engine
from app.models import MedicationLog, MedicationPlan, ReminderLog, User
from app.services import medication
from app.services.ws import manager

logger = logging.getLogger("pillbox.scheduler")
scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
MISSED_AFTER_MINUTES = 60


def _reminder_payload(plan: MedicationPlan, time_str: str, elder_name: str = "") -> dict:
    who = elder_name or "您"
    return {
        "type": "medication_reminder",
        "plan_id": plan.id,
        "medicine_name": plan.medicine_name,
        "dose": plan.dose,
        "time": time_str,
        "text": f"{who}，到吃{plan.medicine_name}的时间了，每次{plan.dose}，请用温水送服。吃完记得告诉我哦。",
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }


async def scan_reminders() -> None:
    """每 N 秒执行一次：到点新建提醒并推送；超过 60 分钟未打卡标记漏服并通知家属。"""
    now = datetime.now()
    ds, hhmm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    try:
        with Session(engine) as session:
            plans = session.exec(select(MedicationPlan).where(MedicationPlan.active == True)).all()  # noqa: E712
            for plan in plans:
                if not medication.plan_active_on(plan, now.date()):
                    continue
                elder = session.get(User, plan.user_id)
                for t in medication.plan_times(plan):
                    if t > hhmm:
                        continue
                    log = session.exec(
                        select(ReminderLog).where(
                            ReminderLog.plan_id == plan.id,
                            ReminderLog.remind_date == ds,
                            ReminderLog.remind_time == t,
                        )
                    ).first()
                    if log is None:
                        # 已通过打卡接口记录过服药（种子数据 / 手动打卡）则直接记 taken，不再重复打扰
                        ds_start = datetime.strptime(ds, "%Y-%m-%d")
                        taken_logs = session.exec(
                            select(MedicationLog).where(
                                MedicationLog.plan_id == plan.id,
                                MedicationLog.status == "taken",
                                MedicationLog.created_at >= ds_start,
                            )
                        ).all()
                        already_taken = sum(1 for x in taken_logs if x.created_at.strftime("%Y-%m-%d") == ds)
                        slot_index = medication.plan_times(plan).index(t)
                        log = ReminderLog(
                            plan_id=plan.id,
                            user_id=plan.user_id,
                            remind_date=ds,
                            remind_time=t,
                            status="taken" if already_taken > slot_index else "pending",
                            handled_at=now if already_taken > slot_index else None,
                        )
                        session.add(log)
                        session.commit()
                        session.refresh(log)
                        if log.status != "pending":
                            continue
                        payload = _reminder_payload(plan, t, elder.full_name if elder else "")
                        payload["reminder_id"] = log.id
                        await manager.send_to_user(plan.user_id, payload)
                        logger.info("推送服药提醒 user=%s plan=%s time=%s", plan.user_id, plan.id, t)
                    elif log.status == "pending":
                        due_at = datetime.strptime(f"{ds} {t}", "%Y-%m-%d %H:%M")
                        if (now - due_at).total_seconds() >= MISSED_AFTER_MINUTES * 60:
                            log.status = "missed"
                            log.handled_at = now
                            session.add(log)
                            session.commit()
                            await _notify_missed(session, plan, t, elder.full_name if elder else "")
    except Exception:
        logger.exception("scan_reminders 执行失败")


async def _notify_missed(session: Session, plan: MedicationPlan, time_str: str, elder_name: str) -> None:
    alert = {
        "type": "missed_alert",
        "plan_id": plan.id,
        "medicine_name": plan.medicine_name,
        "time": time_str,
        "text": f"{elder_name or '老人'} 的 {plan.medicine_name}（{time_str}）超过 1 小时未打卡，可能漏服，请及时关心。",
    }
    await manager.send_to_user(plan.user_id, {**alert, "text": f"您{time_str}的{plan.medicine_name}还没有打卡，是不是忘记了？"})
    family = session.exec(
        select(User).where(User.linked_elder_id == plan.user_id, User.role == "family")
    ).all()
    for member in family:
        await manager.send_to_user(member.id, alert)


async def trigger_test_reminder(session: Session, user_id: int) -> dict:
    """演示用：立即向当前用户推送一条服药提醒（不依赖系统时间）。"""
    plan = session.exec(
        select(MedicationPlan).where(MedicationPlan.user_id == user_id, MedicationPlan.active == True)  # noqa: E712
    ).first()
    elder = session.get(User, user_id)
    if plan is None:
        payload = {
            "type": "medication_reminder",
            "plan_id": None,
            "medicine_name": "示例药品",
            "dose": "1片",
            "time": datetime.now().strftime("%H:%M"),
            "text": f"{elder.full_name if elder else '您'}，这是演示提醒：记得按时服药，用温水送服哦。",
        }
    else:
        payload = _reminder_payload(plan, medication.plan_times(plan)[0], elder.full_name if elder else "")
    sent = await manager.send_to_user(user_id, payload)
    return {"pushed_to": sent, "payload": payload}


def start_scheduler() -> None:
    if scheduler.running:
        return
    scheduler.add_job(scan_reminders, "interval", seconds=settings.reminder_scan_interval, id="scan_reminders", replace_existing=True)
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)