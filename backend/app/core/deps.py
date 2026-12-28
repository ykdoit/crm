"""认证与权限依赖。"""
from typing import List, Optional

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.models import User


def permissions_of(user: User) -> List[str]:
    if not user.role:
        return []
    return list(user.role.permissions or [])


def has_perm(user: User, code: str) -> bool:
    perms = permissions_of(user)
    return "*" in perms or code in perms


def is_all_scope(user: User) -> bool:
    return bool(user.role and user.role.data_scope == "all")


def owner_scope_id(user: User) -> Optional[int]:
    return None if is_all_scope(user) else user.id


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError("请先登录", "AUTH_REQUIRED", 401)
    token = authorization.split(" ", 1)[1].strip()
    user_id = decode_access_token(token)
    if user_id is None:
        raise AppError("登录已过期，请重新登录", "AUTH_INVALID_TOKEN", 401)
    user = db.get(User, user_id)
    if user is None or user.status != "active":
        raise AppError("账号不可用或已被禁用", "AUTH_FORBIDDEN", 403)
    return user


def require_perm(code: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if not has_perm(user, code):
            raise AppError("无权限执行该操作", "FORBIDDEN", 403)
        return user

    return dependency
