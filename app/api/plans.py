"""服药计划 CRUD 接口。"""
import json

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlmodel import Session, select

from app.api.deps import get_current_user, get_owned_medicine, get_owned_plan
from app.core.database import get_session
from app.models import MedicationPlan, User
from app.schemas import PlanCreate, PlanRead, PlanUpdate
from app.services import medication

router = APIRouter(prefix="/api/plans", tags=["服药计划"])


def to_plan_read(plan: MedicationPlan) -> PlanRead:
    return PlanRead(
        id=plan.id,
        user_id=plan.user_id,
        medicine_id=plan.medicine_id,
        medicine_name=plan.medicine_name,
        dose=plan.dose,
        times=medication.plan_times(plan),
        start_date=plan.start_date,
        end_date=plan.end_date,
        notes=plan.notes,
        active=plan.active,
        created_at=plan.created_at,
    )


@router.get("", response_model=list[PlanRead], summary="我的服药计划")
def list_plans(active: bool | None = None, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    stmt = select(MedicationPlan).where(MedicationPlan.user_id == user.id)
    if active is not None:
        stmt = stmt.where(MedicationPlan.active == active)
    plans = session.exec(stmt.order_by(MedicationPlan.id.desc())).all()  # type: ignore[union-attr]
    return [to_plan_read(p) for p in plans]


@router.post("", response_model=PlanRead, status_code=201, summary="新增服药计划")
def create_plan(body: PlanCreate, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    name = body.medicine_name.strip()
    if body.medicine_id is not None:
        med = get_owned_medicine(session, user.id, body.medicine_id)
        name = name or med.name
    if not name:
        raise HTTPException(status_code=422, detail="请填写药品名称或选择药品")
    plan = medication.create_plan(
        session,
        user.id,
        medicine_id=body.medicine_id,
        medicine_name=name,
        dose=body.dose,
        times=body.times,
        start_date=body.start_date,
        end_date=body.end_date,
        notes=body.notes,
    )
    return to_plan_read(plan)


@router.get("/{plan_id}", response_model=PlanRead, summary="计划详情")
def get_plan(plan_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return to_plan_read(get_owned_plan(session, user.id, plan_id))


@router.put("/{plan_id}", response_model=PlanRead, summary="修改服药计划")
def update_plan(plan_id: int, body: PlanUpdate, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    plan = get_owned_plan(session, user.id, plan_id)
    data = body.model_dump(exclude_unset=True)
    if "times" in data and data["times"] is not None:
        plan.times = json.dumps(medication.normalize_times(data.pop("times")), ensure_ascii=False)
    for k, v in data.items():
        setattr(plan, k, v)
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return to_plan_read(plan)


@router.delete("/{plan_id}", status_code=204, summary="删除服药计划")
def delete_plan(plan_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    plan = get_owned_plan(session, user.id, plan_id)
    session.delete(plan)
    session.commit()
    return Response(status_code=204)