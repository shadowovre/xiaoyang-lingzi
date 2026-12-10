"""服药打卡记录与今日日程接口。"""
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import MedicationLog, User
from app.schemas import MedicationLogCreate, MedicationLogRead, ScheduleItem
from app.services import medication

router = APIRouter(prefix="/api", tags=["服药记录与日程"])


@router.get("/logs", response_model=list[MedicationLogRead], summary="服药记录列表")
def list_logs(
    limit: int = Query(default=30, ge=1, le=200),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return list(
        session.exec(
            select(MedicationLog)
            .where(MedicationLog.user_id == user.id)
            .order_by(MedicationLog.id.desc())  # type: ignore[union-attr]
            .limit(limit)
        ).all()
    )


@router.post("/logs", response_model=MedicationLogRead, status_code=201, summary="服药打卡")
def create_log(body: MedicationLogCreate, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return medication.record_medication(
        session, user.id, body.plan_id, body.medicine_name, status=body.status, note=body.note
    )


@router.get("/schedule/today", response_model=list[ScheduleItem], summary="今日服药日程")
def today_schedule(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return [ScheduleItem(**it) for it in medication.today_schedule(session, user.id)]


@router.get("/adherence", summary="近 N 天用药依从率")
def get_adherence(days: int = Query(default=7, ge=1, le=30), user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return medication.adherence(session, user.id, days)