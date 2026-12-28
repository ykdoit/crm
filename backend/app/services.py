"""公共响应、序列化、编号与日志辅助。"""
from datetime import date, datetime
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models import (
    Contract,
    Contact,
    Customer,
    DictItem,
    FollowUp,
    Lead,
    OperationLog,
    Opportunity,
    Payment,
    Role,
    User,
)


def ok(data: Any = None) -> Dict[str, Any]:
    return {"code": "OK", "message": "success", "data": data}


def page_data(items: list, page: int, page_size: int, total: int) -> Dict[str, Any]:
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def iso(value: Optional[Any]) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def role_dict(role: Role) -> Dict[str, Any]:
    return {
        "id": role.id,
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "permissions": list(role.permissions or []),
        "data_scope": role.data_scope,
        "is_system": role.is_system,
        "created_at": iso(role.created_at),
        "updated_at": iso(role.updated_at),
    }


def user_dict(user: User) -> Dict[str, Any]:
    role = user.role
    return {
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "phone": user.phone,
        "status": user.status,
        "role_id": user.role_id,
        "role_code": role.code if role else "",
        "role_name": role.name if role else "",
        "permissions": list(role.permissions or []) if role else [],
        "data_scope": role.data_scope if role else "own",
        "last_login_at": iso(user.last_login_at),
        "created_at": iso(user.created_at),
        "updated_at": iso(user.updated_at),
    }


def owner_dict(user: Optional[User]) -> Dict[str, Any]:
    if not user:
        return {"owner_id": None, "owner_name": "", "owner_username": ""}
    return {
        "owner_id": user.id,
        "owner_name": user.name or user.username,
        "owner_username": user.username,
    }


def lead_dict(row: Lead) -> Dict[str, Any]:
    return {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "source": row.source,
        "contact_name": row.contact_name,
        "contact_phone": row.contact_phone,
        "product_interest": row.product_interest,
        "status": row.status,
        "remark": row.remark,
        "next_follow_at": iso(row.next_follow_at),
        "converted_customer_id": row.converted_customer_id,
        **owner_dict(row.owner),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def contact_dict(row: Contact) -> Dict[str, Any]:
    return {
        "id": row.id,
        "customer_id": row.customer_id,
        "name": row.name,
        "position": row.position,
        "phone": row.phone,
        "email": row.email,
        "wechat": row.wechat,
        "is_primary": bool(row.is_primary),
        "remark": row.remark,
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def customer_dict(row: Customer) -> Dict[str, Any]:
    return {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "industry": row.industry,
        "scale": row.scale,
        "region": row.region,
        "level": row.level,
        "source": row.source,
        "tags": list(row.tags or []),
        "remark": row.remark,
        "status": row.status,
        "contact_count": len(row.contacts or []),
        **owner_dict(row.owner),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def follow_up_dict(row: FollowUp) -> Dict[str, Any]:
    return {
        "id": row.id,
        "lead_id": row.lead_id,
        "lead_name": row.lead.name if row.lead else "",
        "customer_id": row.customer_id,
        "customer_name": row.customer.name if row.customer else "",
        "opportunity_id": row.opportunity_id,
        "opportunity_name": row.opportunity.name if row.opportunity else "",
        "method": row.method,
        "content": row.content,
        "next_follow_at": iso(row.next_follow_at),
        **owner_dict(row.owner),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def opportunity_dict(row: Opportunity) -> Dict[str, Any]:
    return {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "customer_id": row.customer_id,
        "customer_name": row.customer.name if row.customer else "",
        "stage": row.stage,
        "amount": float(row.amount or 0),
        "expected_close_date": iso(row.expected_close_date),
        "loss_reason": row.loss_reason,
        "remark": row.remark,
        **owner_dict(row.owner),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def contract_dict(row: Contract) -> Dict[str, Any]:
    payments = row.payments or []
    paid_amount = round(sum(float(p.amount or 0) for p in payments if p.paid_date), 2)
    amount = float(row.amount or 0)
    return {
        "id": row.id,
        "contract_no": row.contract_no,
        "name": row.name,
        "customer_id": row.customer_id,
        "customer_name": row.customer.name if row.customer else "",
        "opportunity_id": row.opportunity_id,
        "amount": amount,
        "paid_amount": paid_amount,
        "unpaid_amount": round(max(0.0, amount - paid_amount), 2),
        "sign_date": iso(row.sign_date),
        "start_date": iso(row.start_date),
        "end_date": iso(row.end_date),
        "status": row.status,
        "remark": row.remark,
        "payment_count": len(payments),
        **owner_dict(row.owner),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def payment_status(row: Payment) -> str:
    if row.paid_date:
        return "paid"
    if row.due_date and row.due_date < date.today():
        return "overdue"
    return "pending"


def payment_dict(row: Payment) -> Dict[str, Any]:
    contract = row.contract
    owner = contract.owner if contract else None
    return {
        "id": row.id,
        "contract_id": row.contract_id,
        "contract_no": contract.contract_no if contract else "",
        "contract_name": contract.name if contract else "",
        "customer_name": contract.customer.name if contract and contract.customer else "",
        "amount": float(row.amount or 0),
        "due_date": iso(row.due_date),
        "paid_date": iso(row.paid_date),
        "method": row.method,
        "remark": row.remark,
        "status": payment_status(row),
        **owner_dict(owner),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def dict_item_dict(row: DictItem) -> Dict[str, Any]:
    return {
        "id": row.id,
        "category": row.category,
        "label": row.label,
        "value": row.value,
        "sort_order": row.sort_order,
        "enabled": bool(row.enabled),
        "created_at": iso(row.created_at),
        "updated_at": iso(row.updated_at),
    }


def log_dict(row: OperationLog) -> Dict[str, Any]:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "username": row.username,
        "module": row.module,
        "action": row.action,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "detail": row.detail or {},
        "ip": row.ip,
        "created_at": iso(row.created_at),
    }


def gen_code(db: Session, model, field_name: str, prefix: str) -> str:
    import random
    from datetime import datetime as _dt

    field = getattr(model, field_name)
    for _ in range(100):
        text = f"{prefix}{_dt.now().strftime('%Y%m%d')}{random.randint(1000, 9999)}"
        if db.query(model).filter(field == text).first() is None:
            return text
    return f"{prefix}{_dt.now().strftime('%Y%m%d%H%M%S')}"


def log_operation(
    db: Session,
    user: Optional[User],
    module: str,
    action: str,
    target_type: str = "",
    target_id: Optional[Any] = None,
    detail: Optional[Dict[str, Any]] = None,
    ip: str = "",
) -> None:
    db.add(
        OperationLog(
            user_id=user.id if user else None,
            username=user.username if user else "",
            module=module,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            detail=detail or {},
            ip=ip,
        )
    )
