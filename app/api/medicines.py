"""药品 CRUD 接口。"""
from fastapi import APIRouter, Depends, Response
from sqlmodel import Session, select

from app.api.deps import get_current_user, get_owned_medicine
from app.core.database import get_session
from app.models import Medicine, User
from app.schemas import MedicineCreate, MedicineRead, MedicineUpdate

router = APIRouter(prefix="/api/medicines", tags=["药品管理"])


@router.get("", response_model=list[MedicineRead], summary="我的药品列表")
def list_medicines(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return list(
        session.exec(select(Medicine).where(Medicine.user_id == user.id).order_by(Medicine.id.desc())).all()  # type: ignore[union-attr]
    )


@router.post("", response_model=MedicineRead, status_code=201, summary="手动新增药品")
def create_medicine(body: MedicineCreate, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    data = body.model_dump()
    data["source"] = "manual"
    med = Medicine(user_id=user.id, **data)
    session.add(med)
    session.commit()
    session.refresh(med)
    return med


@router.get("/{medicine_id}", response_model=MedicineRead, summary="药品详情")
def get_medicine(medicine_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_owned_medicine(session, user.id, medicine_id)


@router.put("/{medicine_id}", response_model=MedicineRead, summary="修改药品信息")
def update_medicine(
    medicine_id: int, body: MedicineUpdate, user: User = Depends(get_current_user), session: Session = Depends(get_session)
):
    med = get_owned_medicine(session, user.id, medicine_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(med, k, v)
    session.add(med)
    session.commit()
    session.refresh(med)
    return med


@router.delete("/{medicine_id}", status_code=204, summary="删除药品")
def delete_medicine(medicine_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    med = get_owned_medicine(session, user.id, medicine_id)
    session.delete(med)
    session.commit()
    return Response(status_code=204)