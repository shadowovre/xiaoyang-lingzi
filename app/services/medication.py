"""用药领域服务：计划、今日日程、服药打卡、依从率统计（工具与 API 共用）。"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from sqlmodel import Session, select

from app.models import MedicationLog, MedicationPlan, ReminderLog

TIME_RE = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d$")
DATE_FMT = "%Y-%m-%d"


def today_str() -> str:
    return date.today().strftime(DATE_FMT)


def normalize_times(times: list[str]) -> list[str]:
    out = []
    for t in times or []:
        t = (t or "").strip().replace("：", ":")
        m = re.match(r"^(\d{1,2}):(\d{2})$", t)
        if not m:
            continue
        h, mi = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= mi <= 59:
            out.append(f"{h:02d}:{mi:02d}")
    return sorted(set(out)) or ["08:00"]


def plan_times(plan: MedicationPlan) -> list[str]:
    try:
        return normalize_times(json.loads(plan.times or "[]"))
    except (json.JSONDecodeError, TypeError):
        return ["08:00"]


def plan_active_on(plan: MedicationPlan, day: date) -> bool:
    if not plan.active:
        return False
    ds = day.strftime(DATE_FMT)
    if plan.start_date and ds < plan.start_date:
        return False
    if plan.end_date and ds > plan.end_date:
        return False
    return True


def active_plans(session: Session, user_id: int) -> list[MedicationPlan]:
    return list(session.exec(select(MedicationPlan).where(MedicationPlan.user_id == user_id)).all())


def today_schedule(session: Session, user_id: int) -> list[dict]:
    day = date.today()
    ds = today_str()
    items: list[dict] = []
    for plan in active_plans(session, user_id):
        if not plan_active_on(plan, day):
            continue
        today_logs = session.exec(
            select(MedicationLog).where(
                MedicationLog.user_id == user_id,
                MedicationLog.plan_id == plan.id,
                MedicationLog.status == "taken",
            )
        ).all()
        taken_count = sum(1 for log in today_logs if log.created_at.strftime(DATE_FMT) == ds)
        for idx, t in enumerate(plan_times(plan)):
            r = session.exec(
                select(ReminderLog).where(
                    ReminderLog.plan_id == plan.id,
                    ReminderLog.remind_date == ds,
                    ReminderLog.remind_time == t,
                )
            ).first()
            if r and r.status in ("taken", "skipped"):
                status = r.status
            elif taken_count > idx:
                status = "taken"
            else:
                status = "pending"
            items.append(
                {
                    "reminder_id": r.id if r else None,
                    "plan_id": plan.id,
                    "medicine_name": plan.medicine_name,
                    "dose": plan.dose,
                    "time": t,
                    "status": status,
                }
            )
    items.sort(key=lambda x: x["time"])
    return items


def create_plan(
    session: Session,
    user_id: int,
    medicine_id: int | None,
    medicine_name: str,
    dose: str,
    times: list[str],
    start_date: str = "",
    end_date: str = "",
    notes: str = "",
) -> MedicationPlan:
    plan = MedicationPlan(
        user_id=user_id,
        medicine_id=medicine_id,
        medicine_name=medicine_name.strip(),
        dose=(dose or "1片").strip(),
        times=json.dumps(normalize_times(times), ensure_ascii=False),
        start_date=start_date or today_str(),
        end_date=end_date or "",
        notes=notes or "",
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def record_medication(
    session: Session, user_id: int, plan_id: int | None, medicine_name: str, status: str = "taken", note: str = ""
) -> MedicationLog:
    plan: MedicationPlan | None = None
    if plan_id:
        plan = session.get(MedicationPlan, plan_id)
        if plan and plan.user_id != user_id:
            plan = None
    if plan is None and medicine_name:
        for p in active_plans(session, user_id):
            if medicine_name in p.medicine_name or p.medicine_name in medicine_name:
                plan = p
                break
    if plan is not None:
        plan_id = plan.id
        medicine_name = plan.medicine_name
    log = MedicationLog(user_id=user_id, plan_id=plan_id, medicine_name=medicine_name, status=status, note=note)
    session.add(log)
    session.commit()
    session.refresh(log)
    # 同步更新今日待提醒记录（取该计划最早的 pending 提醒）
    if plan is not None:
        ds = today_str()
        pending = session.exec(
            select(ReminderLog).where(
                ReminderLog.plan_id == plan.id,
                ReminderLog.remind_date == ds,
                ReminderLog.status == "pending",
            )
        ).all()
        if pending:
            pending[0].status = status
            pending[0].handled_at = datetime.now()
            session.add(pending[0])
            session.commit()
    return log


def adherence(session: Session, user_id: int, days: int = 7) -> dict:
    today = date.today()
    plans = active_plans(session, user_id)
    logs = session.exec(select(MedicationLog).where(MedicationLog.user_id == user_id)).all()
    taken_by_day: dict[str, int] = {}
    for log in logs:
        if log.status == "taken":
            k = log.created_at.strftime(DATE_FMT)
            taken_by_day[k] = taken_by_day.get(k, 0) + 1

    weekly = []
    total_due = total_taken = 0
    for i in range(days - 1, -1, -1):
        day = today - timedelta(days=i)
        ds = day.strftime(DATE_FMT)
        due = sum(len(plan_times(p)) for p in plans if plan_active_on(p, day))
        taken = min(taken_by_day.get(ds, 0), due) if due else 0
        total_due += due
        total_taken += taken
        weekly.append({"date": ds, "due": due, "taken": taken, "rate": round(taken / due * 100) if due else 0})
    rate = round(total_taken / total_due * 100, 1) if total_due else 0.0
    return {"days": days, "due": total_due, "taken": total_taken, "rate": rate, "weekly": weekly}