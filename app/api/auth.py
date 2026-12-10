"""认证接口：注册、登录（JSON / OAuth2 表单）、当前用户信息。"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select

from app.api.deps import get_current_user
from app.core.database import get_session
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas import TokenOut, UserLogin, UserRead, UserRegister

router = APIRouter(prefix="/api/auth", tags=["认证"])


def _issue(user: User) -> TokenOut:
    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenOut(access_token=token, user=UserRead.model_validate(user))


@router.post("/register", response_model=TokenOut, status_code=201, summary="注册")
def register(body: UserRegister, session: Session = Depends(get_session)) -> TokenOut:
    if session.exec(select(User).where(User.username == body.username)).first():
        raise HTTPException(status_code=409, detail="用户名已存在")
    linked_id = None
    if body.role == "family" and body.linked_elder_username:
        elder = session.exec(select(User).where(User.username == body.linked_elder_username, User.role == "elder")).first()
        if elder is None:
            raise HTTPException(status_code=404, detail="绑定的老人账号不存在")
        linked_id = elder.id
    user = User(
        username=body.username,
        hashed_password=hash_password(body.password),
        role=body.role,
        full_name=body.full_name or body.username,
        age=body.age,
        linked_elder_id=linked_id,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return _issue(user)


@router.post("/login", response_model=TokenOut, summary="登录（JSON）")
def login(body: UserLogin, session: Session = Depends(get_session)) -> TokenOut:
    user = session.exec(select(User).where(User.username == body.username)).first()
    if user is None or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return _issue(user)


@router.post("/token", response_model=TokenOut, summary="登录（OAuth2 表单，供 Swagger 使用）")
def token(form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)) -> TokenOut:
    user = session.exec(select(User).where(User.username == form.username)).first()
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return _issue(user)


@router.get("/me", response_model=UserRead, summary="当前登录用户")
def me(user: User = Depends(get_current_user)) -> User:
    return user