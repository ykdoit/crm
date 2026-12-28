"""认证接口。"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import AppError
from app.core.security import create_access_token, verify_password
from app.core.utils import utcnow
from app.models import OperationLog, User
from app.schemas import LoginIn
from app.services import log_operation, ok, user_dict

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


@router.post("/login")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    account = payload.account.strip()
    user = db.query(User).filter((User.username == account) | (User.phone == account)).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        db.add(OperationLog(username=account, module="auth", action="login_failed", ip=_client_ip(request)))
        db.commit()
        raise AppError("账号或密码错误", "AUTH_INVALID_CREDENTIALS", 401)
    if user.status != "active":
        raise AppError("账号已被禁用，请联系管理员", "AUTH_FORBIDDEN", 403)
    user.last_login_at = utcnow()
    log_operation(db, user, "auth", "login", "user", user.id, ip=_client_ip(request))
    db.commit()
    db.refresh(user)
    return ok({"access_token": create_access_token(user.id), "token_type": "bearer", "user": user_dict(user)})


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return ok(user_dict(user))


@router.post("/logout")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_operation(db, user, "auth", "logout", "user", user.id, ip=_client_ip(request))
    db.commit()
    return ok({"logged_out": True})
