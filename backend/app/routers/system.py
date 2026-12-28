"""系统管理接口：用户、角色、数据字典与操作日志。"""
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_perm
from app.core.errors import AppError
from app.core.security import hash_password
from app.models import (
    Contract,
    Customer,
    DictItem,
    FollowUp,
    Lead,
    OperationLog,
    Opportunity,
    Role,
    User,
)
from app.schemas import DictIn, DictUpdate, RoleIn, RoleUpdate, UserIn, UserUpdate
from app.services import dict_item_dict, gen_code, log_dict, log_operation, ok, page_data, role_dict, user_dict

router = APIRouter(prefix="/admin", tags=["system"])

PERMISSIONS = [
    {"code": "lead:read", "name": "查看线索"},
    {"code": "lead:write", "name": "维护线索"},
    {"code": "customer:read", "name": "查看客户"},
    {"code": "customer:write", "name": "维护客户"},
    {"code": "followup:read", "name": "查看跟进记录"},
    {"code": "followup:write", "name": "维护跟进记录"},
    {"code": "opportunity:read", "name": "查看商机"},
    {"code": "opportunity:write", "name": "维护商机"},
    {"code": "contract:read", "name": "查看合同"},
    {"code": "contract:write", "name": "维护合同"},
    {"code": "payment:read", "name": "查看回款"},
    {"code": "payment:write", "name": "维护回款"},
    {"code": "report:read", "name": "查看看板报表"},
    {"code": "report:export", "name": "导出报表"},
    {"code": "system:user", "name": "管理用户"},
    {"code": "system:role", "name": "管理角色"},
    {"code": "system:dict", "name": "管理数据字典"},
    {"code": "system:log", "name": "查看操作日志"},
]


def _ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _get_or_404(db: Session, model, obj_id: int, label: str):
    row = db.get(model, obj_id)
    if row is None:
        raise AppError(f"{label}不存在", "NOT_FOUND", 404)
    return row


@router.get("/permissions")
def permissions(_user: User = Depends(require_perm("system:role"))):
    return ok({"items": PERMISSIONS})


# ---------------- 用户 ----------------
@router.get("/users")
def user_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=200),
    keyword: str = "",
    status: str = "",
    role_id: Optional[int] = None,
    _user: User = Depends(require_perm("system:user")),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(User.username.ilike(pattern), User.name.ilike(pattern), User.phone.ilike(pattern)))
    if status:
        query = query.filter(User.status == status)
    if role_id is not None:
        query = query.filter(User.role_id == role_id)
    query = query.order_by(User.id.asc())
    total = query.order_by(None).count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return ok(page_data([user_dict(row) for row in rows], page, page_size, total))


@router.post("/users")
def user_create(payload: UserIn, request: Request, operator: User = Depends(require_perm("system:user")), db: Session = Depends(get_db)):
    username = payload.username.strip()
    if db.query(User).filter(User.username == username).first():
        raise AppError("用户名已存在", "CONFLICT", 409)
    role = None
    if payload.role_id is not None:
        role = _get_or_404(db, Role, payload.role_id, "角色")
    if payload.status not in ("active", "disabled"):
        raise AppError("用户状态不正确", "VALIDATION_ERROR", 400)
    row = User(
        username=username,
        password_hash=hash_password(payload.password),
        name=payload.name or username,
        phone=(payload.phone or "").strip() or None,
        status=payload.status,
        role_id=role.id if role else None,
    )
    db.add(row)
    db.flush()
    log_operation(db, operator, "system", "user.create", "user", row.id, {"username": username}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(user_dict(row))


@router.put("/users/{user_id}")
def user_update(user_id: int, payload: UserUpdate, request: Request, operator: User = Depends(require_perm("system:user")), db: Session = Depends(get_db)):
    row = _get_or_404(db, User, user_id, "用户")
    data = payload.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        row.password_hash = hash_password(data.pop("password"))
    else:
        data.pop("password", None)
    if "status" in data:
        if data["status"] not in ("active", "disabled"):
            raise AppError("用户状态不正确", "VALIDATION_ERROR", 400)
        if row.id == operator.id and data["status"] != "active":
            raise AppError("不能禁用当前登录账号", "CONFLICT", 409)
    if "role_id" in data and data["role_id"] is not None:
        _get_or_404(db, Role, data["role_id"], "角色")
    for key, value in data.items():
        if key == "phone":
            value = (value or "").strip() or None
        setattr(row, key, value)
    log_operation(db, operator, "system", "user.update", "user", row.id, {"fields": list(payload.model_dump(exclude_unset=True).keys())}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(user_dict(row))


@router.delete("/users/{user_id}")
def user_delete(user_id: int, request: Request, operator: User = Depends(require_perm("system:user")), db: Session = Depends(get_db)):
    if user_id == operator.id:
        raise AppError("不能删除当前登录账号", "CONFLICT", 409)
    row = _get_or_404(db, User, user_id, "用户")
    used = any(
        db.query(model).filter(model.owner_id == user_id).first()
        for model in (Lead, Customer, Opportunity, Contract, FollowUp)
    )
    if used:
        raise AppError("该用户存在业务数据，请改为禁用账号", "CONFLICT", 409)
    db.delete(row)
    log_operation(db, operator, "system", "user.delete", "user", user_id, {}, _ip(request))
    db.commit()
    return ok({"id": user_id, "deleted": True})


# ---------------- 角色 ----------------
@router.get("/roles")
def role_list(_user: User = Depends(require_perm("system:role")), db: Session = Depends(get_db)):
    rows = db.query(Role).order_by(Role.id.asc()).all()
    items = []
    for row in rows:
        data = role_dict(row)
        data["user_count"] = db.query(func.count(User.id)).filter(User.role_id == row.id).scalar() or 0
        items.append(data)
    return ok({"items": items, "total": len(items)})


@router.post("/roles")
def role_create(payload: RoleIn, request: Request, operator: User = Depends(require_perm("system:role")), db: Session = Depends(get_db)):
    code = payload.code.strip()
    if db.query(Role).filter(Role.code == code).first():
        raise AppError("角色编码已存在", "CONFLICT", 409)
    if payload.data_scope not in ("all", "own"):
        raise AppError("数据范围仅支持 all 或 own", "VALIDATION_ERROR", 400)
    row = Role(
        code=code,
        name=payload.name,
        description=payload.description,
        permissions=list(payload.permissions or []),
        data_scope=payload.data_scope,
        is_system=False,
    )
    db.add(row)
    db.flush()
    log_operation(db, operator, "system", "role.create", "role", row.id, {"code": code}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(role_dict(row))


@router.put("/roles/{role_id}")
def role_update(role_id: int, payload: RoleUpdate, request: Request, operator: User = Depends(require_perm("system:role")), db: Session = Depends(get_db)):
    row = _get_or_404(db, Role, role_id, "角色")
    data = payload.model_dump(exclude_unset=True)
    if "data_scope" in data and data["data_scope"] not in ("all", "own"):
        raise AppError("数据范围仅支持 all 或 own", "VALIDATION_ERROR", 400)
    if "permissions" in data and data["permissions"] is not None:
        data["permissions"] = list(data["permissions"])
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, operator, "system", "role.update", "role", row.id, {}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(role_dict(row))


@router.delete("/roles/{role_id}")
def role_delete(role_id: int, request: Request, operator: User = Depends(require_perm("system:role")), db: Session = Depends(get_db)):
    row = _get_or_404(db, Role, role_id, "角色")
    if row.is_system:
        raise AppError("系统内置角色不能删除", "CONFLICT", 409)
    if db.query(User).filter(User.role_id == role_id).first():
        raise AppError("角色已绑定用户，不能删除", "CONFLICT", 409)
    db.delete(row)
    log_operation(db, operator, "system", "role.delete", "role", role_id, {}, _ip(request))
    db.commit()
    return ok({"id": role_id, "deleted": True})


# ---------------- 数据字典 ----------------
@router.get("/dicts")
def dict_list(
    category: str = "",
    _user: User = Depends(require_perm("system:dict")),
    db: Session = Depends(get_db),
):
    query = db.query(DictItem)
    if category:
        query = query.filter(DictItem.category == category)
    rows = query.order_by(DictItem.category.asc(), DictItem.sort_order.asc(), DictItem.id.asc()).all()
    categories = [row[0] for row in db.query(DictItem.category).distinct().order_by(DictItem.category.asc()).all()]
    return ok({"items": [dict_item_dict(row) for row in rows], "total": len(rows), "categories": categories})


@router.post("/dicts")
def dict_create(payload: DictIn, request: Request, operator: User = Depends(require_perm("system:dict")), db: Session = Depends(get_db)):
    exists = db.query(DictItem).filter(DictItem.category == payload.category, DictItem.value == payload.value).first()
    if exists:
        raise AppError("同一字典分类下 value 已存在", "CONFLICT", 409)
    row = DictItem(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, operator, "system", "dict.create", "dict", row.id, {"category": row.category}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(dict_item_dict(row))


@router.put("/dicts/{item_id}")
def dict_update(item_id: int, payload: DictUpdate, request: Request, operator: User = Depends(require_perm("system:dict")), db: Session = Depends(get_db)):
    row = _get_or_404(db, DictItem, item_id, "字典项")
    data = payload.model_dump(exclude_unset=True)
    category = data.get("category", row.category)
    value = data.get("value", row.value)
    exists = db.query(DictItem).filter(DictItem.category == category, DictItem.value == value, DictItem.id != item_id).first()
    if exists:
        raise AppError("同一字典分类下 value 已存在", "CONFLICT", 409)
    for key, val in data.items():
        setattr(row, key, val)
    log_operation(db, operator, "system", "dict.update", "dict", row.id, {}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(dict_item_dict(row))


@router.delete("/dicts/{item_id}")
def dict_delete(item_id: int, request: Request, operator: User = Depends(require_perm("system:dict")), db: Session = Depends(get_db)):
    row = _get_or_404(db, DictItem, item_id, "字典项")
    db.delete(row)
    log_operation(db, operator, "system", "dict.delete", "dict", item_id, {}, _ip(request))
    db.commit()
    return ok({"id": item_id, "deleted": True})


# ---------------- 操作日志 ----------------
@router.get("/logs")
def log_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=200),
    module: str = "",
    action: str = "",
    username: str = "",
    keyword: str = "",
    _user: User = Depends(require_perm("system:log")),
    db: Session = Depends(get_db),
):
    query = db.query(OperationLog)
    if module:
        query = query.filter(OperationLog.module == module)
    if action:
        query = query.filter(OperationLog.action == action)
    if username.strip():
        query = query.filter(OperationLog.username.ilike(f"%{username.strip()}%"))
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(OperationLog.module.ilike(pattern), OperationLog.action.ilike(pattern), OperationLog.target_type.ilike(pattern)))
    query = query.order_by(OperationLog.created_at.desc(), OperationLog.id.desc())
    total = query.order_by(None).count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return ok(page_data([log_dict(row) for row in rows], page, page_size, total))
