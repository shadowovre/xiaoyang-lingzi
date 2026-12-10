"""通用依赖：数据库会话、JWT 鉴权、资源归属校验。"""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.core.database import get_session
from app.core.security import decode_access_token
from app.models import Medicine, MedicationPlan, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def get_current_user(
    token: str | None = Depends(oauth2_scheme), session: Session = Depends(get_session)
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="登录状态无效或已过期，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_error
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise credentials_error
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise credentials_error from None
    user = session.get(User, user_id)
    if user is None:
        raise credentials_error
    return user


def get_owned_medicine(session: Session, user_id: int, medicine_id: int) -> Medicine:
    med = session.get(Medicine, medicine_id)
    if med is None or med.user_id != user_id:
        raise HTTPException(status_code=404, detail="药品不存在")
    return med


def get_owned_plan(session: Session, user_id: int, plan_id: int) -> MedicationPlan:
    plan = session.get(MedicationPlan, plan_id)
    if plan is None or plan.user_id != user_id:
        raise HTTPException(status_code=404, detail="服药计划不存在")
    return plan