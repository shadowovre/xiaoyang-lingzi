"""家属端接口：远程查看老人的用药计划、今日日程、近期记录、依从率与风险提醒。"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.api.deps import get_current_user
from app.api.plans import to_plan_read
from app.core.database import get_session
from app.models import Medicine, MedicationLog, MedicationPlan, ReminderLog, User
from app.schemas import FamilyOverview, MedicationLogRead, PlanRead, ScheduleItem
from app.services import medication
from app.services.vision import _expiry_warnings as expiry_warnings

router = APIRouter(prefix="/api/family", tags=["家属端"])


@router.get("/overview", response_model=FamilyOverview, summary="家属总览")
def overview(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> FamilyOverview:
    if user.role == "family":
        if not user.linked_elder_id:
            raise HTTPException(status_code=400, detail="当前家属账号尚未绑定老人账号")
        elder_id = user.linked_elder_id
    else:
        elder_id = user.id
    elder = session.get(User, elder_id)
    if elder is None:
        raise HTTPException(status_code=404, detail="老人账号不存在")

    plans = session.exec(
        select(MedicationPlan).where(MedicationPlan.user_id == elder_id, MedicationPlan.active == True)  # noqa: E712
    ).all()
    schedule = [ScheduleItem(**it) for it in medication.today_schedule(session, elder_id)]
    logs = session.exec(
        select(MedicationLog).where(MedicationLog.user_id == elder_id).order_by(MedicationLog.id.desc()).limit(10)  # type: ignore[union-attr]
    ).all()
    stat = medication.adherence(session, elder_id, 7)

    alerts: list[str] = []
    now_hm = datetime.now().strftime("%H:%M")
    for it in schedule:
        if it.status == "pending" and it.time < now_hm:
            alerts.append(f"今日 {it.time} 的 {it.medicine_name} 尚未打卡，可能漏服")
    missed_today = session.exec(
        select(ReminderLog).where(
            ReminderLog.user_id == elder_id, ReminderLog.remind_date == medication.today_str(), ReminderLog.status == "missed"
        )
    ).all()
    for r in missed_today:
        alerts.append(f"今日 {r.remind_time} 的提醒已超时未处理")
    # 临期 / 过期药品提醒
    for med in session.exec(select(Medicine).where(Medicine.user_id == elder_id)).all():
        for w in expiry_warnings(med.expiry_date):
            alerts.append(f"{med.name}：{w}")
    if stat["due"] and stat["rate"] < 80:
        alerts.append(f"近 7 天依从率为 {stat['rate']}%，低于 80%，建议多关心提醒")
    # 去重保序
    alerts = list(dict.fromkeys(alerts))

    due_today = len(schedule)
    taken_today = sum(1 for it in schedule if it.status == "taken")
    return FamilyOverview(
        elder_name=elder.full_name or elder.username,
        today_total=due_today,
        today_taken=taken_today,
        adherence_rate=stat["rate"],
        plans=[to_plan_read(p) for p in plans],
        today_schedule=schedule,
        recent_logs=[MedicationLogRead.model_validate(x) for x in logs],
        alerts=alerts,
        weekly=stat["weekly"],
    )