"""CRM 业务接口：线索、客户、联系人、跟进、商机、合同回款。"""
from datetime import date
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, has_perm, owner_scope_id, require_perm
from app.core.errors import AppError
from app.models import (
    Contact,
    Contract,
    Customer,
    DictItem,
    FollowUp,
    Lead,
    Opportunity,
    Payment,
    User,
)
from app.schemas import (
    AssignIn,
    ContactIn,
    ContactUpdate,
    ContractIn,
    ContractUpdate,
    CustomerIn,
    CustomerUpdate,
    FollowUpIn,
    FollowUpUpdate,
    LeadIn,
    LeadUpdate,
    OpportunityIn,
    OpportunityUpdate,
    PaymentIn,
    PaymentUpdate,
    TransferIn,
)
from app.services import (
    contact_dict,
    contract_dict,
    customer_dict,
    follow_up_dict,
    gen_code,
    iso,
    lead_dict,
    log_operation,
    ok,
    opportunity_dict,
    page_data,
    payment_dict,
    payment_status,
)

router = APIRouter(prefix="/crm", tags=["crm"])

LEAD_STATUSES = {"new", "following", "converted", "invalid"}
OPPORTUNITY_STAGES = {"initial", "requirement", "proposal", "negotiation", "won", "lost"}
CONTRACT_STATUSES = {"draft", "active", "completed", "terminated"}


def _ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _ensure_dict(value: str, allowed: set, label: str) -> str:
    if value not in allowed:
        raise AppError(f"{label}不正确", "VALIDATION_ERROR", 400)
    return value


def _active_user(db: Session, user_id: int) -> User:
    owner = db.get(User, user_id)
    if owner is None or owner.status != "active":
        raise AppError("负责人不存在或已禁用", "VALIDATION_ERROR", 400)
    return owner


def _resolve_owner(db: Session, user: User, requested: Optional[int]) -> int:
    scope = owner_scope_id(user)
    if scope is not None:
        return scope
    if requested is not None:
        return _active_user(db, requested).id
    return user.id


def _scope_query(query, model, user: User):
    scope = owner_scope_id(user)
    if scope is not None:
        query = query.filter(model.owner_id == scope)
    return query


def _get_scoped(db: Session, model, obj_id: int, user: User, label: str):
    row = db.get(model, obj_id)
    if row is None:
        raise AppError(f"{label}不存在", "NOT_FOUND", 404)
    scope = owner_scope_id(user)
    if scope is not None and getattr(row, "owner_id", None) != scope:
        raise AppError(f"无权访问该{label}", "FORBIDDEN", 403)
    return row


def _can_access_customer(db: Session, customer_id: int, user: User) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise AppError("客户不存在", "NOT_FOUND", 404)
    scope = owner_scope_id(user)
    if scope is not None and customer.owner_id != scope:
        raise AppError("无权访问该客户", "FORBIDDEN", 403)
    return customer


def _paginate(query, page: int, page_size: int):
    total = query.order_by(None).count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return items, total


# ---------------- 元数据 ----------------
@router.get("/meta")
def crm_meta(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owners = db.query(User).filter(User.status == "active").order_by(User.id.asc()).all()
    dict_rows = (
        db.query(DictItem)
        .filter(DictItem.enabled.is_(True))
        .order_by(DictItem.category.asc(), DictItem.sort_order.asc(), DictItem.id.asc())
        .all()
    )
    dicts: Dict[str, list] = {}
    for row in dict_rows:
        dicts.setdefault(row.category, []).append({"label": row.label, "value": row.value})
    return ok({
        "owners": [{"id": u.id, "name": u.name or u.username, "username": u.username} for u in owners],
        "dicts": dicts,
        "lead_statuses": [
            {"label": "新线索", "value": "new"}, {"label": "跟进中", "value": "following"},
            {"label": "已转客户", "value": "converted"}, {"label": "无效线索", "value": "invalid"},
        ],
        "opportunity_stages": [
            {"label": "初步接触", "value": "initial"}, {"label": "需求确认", "value": "requirement"},
            {"label": "方案报价", "value": "proposal"}, {"label": "商务谈判", "value": "negotiation"},
            {"label": "赢单", "value": "won"}, {"label": "输单", "value": "lost"},
        ],
        "contract_statuses": [
            {"label": "草稿", "value": "draft"}, {"label": "执行中", "value": "active"},
            {"label": "已完成", "value": "completed"}, {"label": "已终止", "value": "terminated"},
        ],
        "customer_levels": [
            {"label": "重点客户", "value": "key"}, {"label": "普通客户", "value": "normal"},
            {"label": "潜在客户", "value": "potential"},
        ],
    })


# ---------------- 线索 ----------------
@router.get("/leads")
def lead_list(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    keyword: str = "",
    status: str = "",
    owner_id: Optional[int] = None,
    user: User = Depends(require_perm("lead:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Lead)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Lead.name.ilike(pattern), Lead.code.ilike(pattern), Lead.contact_name.ilike(pattern), Lead.contact_phone.ilike(pattern)))
    if status:
        query = query.filter(Lead.status == status)
    if owner_id is not None:
        query = query.filter(Lead.owner_id == owner_id)
    query = _scope_query(query, Lead, user)
    query = query.order_by(Lead.updated_at.desc(), Lead.id.desc())
    items, total = _paginate(query, page, page_size)
    return ok(page_data([lead_dict(row) for row in items], page, page_size, total))


@router.post("/leads")
def lead_create(payload: LeadIn, request: Request, user: User = Depends(require_perm("lead:write")), db: Session = Depends(get_db)):
    _ensure_dict(payload.status, LEAD_STATUSES, "线索状态")
    data = payload.model_dump()
    data["owner_id"] = _resolve_owner(db, user, payload.owner_id)
    row = Lead(code=gen_code(db, Lead, "code", "LD"), created_by=user.id, **data)
    db.add(row)
    db.flush()
    log_operation(db, user, "lead", "create", "lead", row.id, {"name": row.name}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(lead_dict(row))


@router.put("/leads/{lead_id}")
def lead_update(lead_id: int, payload: LeadUpdate, request: Request, user: User = Depends(require_perm("lead:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Lead, lead_id, user, "线索")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and not (data["name"] or "").strip():
        raise AppError("线索名称不能为空", "VALIDATION_ERROR", 400)
    if "status" in data:
        _ensure_dict(data["status"], LEAD_STATUSES, "线索状态")
    if "owner_id" in data:
        if owner_scope_id(user) is not None and data["owner_id"] != user.id:
            raise AppError("无权限分配线索给其他负责人", "FORBIDDEN", 403)
        data["owner_id"] = _resolve_owner(db, user, data["owner_id"])
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, user, "lead", "update", "lead", row.id, {"fields": list(data.keys())}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(lead_dict(row))


@router.post("/leads/{lead_id}/assign")
def lead_assign(lead_id: int, payload: AssignIn, request: Request, user: User = Depends(require_perm("lead:write")), db: Session = Depends(get_db)):
    if owner_scope_id(user) is not None:
        raise AppError("无权限分配线索", "FORBIDDEN", 403)
    row = _get_scoped(db, Lead, lead_id, user, "线索")
    row.owner_id = _active_user(db, payload.owner_id).id
    log_operation(db, user, "lead", "assign", "lead", row.id, {"owner_id": row.owner_id}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(lead_dict(row))


@router.post("/leads/{lead_id}/convert")
def lead_convert(lead_id: int, request: Request, user: User = Depends(require_perm("lead:write")), db: Session = Depends(get_db)):
    if not has_perm(user, "customer:write"):
        raise AppError("无权限创建客户", "FORBIDDEN", 403)
    row = _get_scoped(db, Lead, lead_id, user, "线索")
    if row.converted_customer_id:
        existing = db.get(Customer, row.converted_customer_id)
        if existing:
            return ok({"lead": lead_dict(row), "customer": customer_dict(existing)})
    customer = Customer(
        code=gen_code(db, Customer, "code", "CUS"),
        name=row.name,
        source=row.source,
        level="potential",
        owner_id=row.owner_id,
        remark=row.remark,
        created_by=user.id,
    )
    db.add(customer)
    db.flush()
    row.status = "converted"
    row.converted_customer_id = customer.id
    log_operation(db, user, "lead", "convert", "lead", row.id, {"customer_id": customer.id}, _ip(request))
    db.commit()
    db.refresh(row)
    db.refresh(customer)
    return ok({"lead": lead_dict(row), "customer": customer_dict(customer)})


@router.delete("/leads/{lead_id}")
def lead_delete(lead_id: int, request: Request, user: User = Depends(require_perm("lead:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Lead, lead_id, user, "线索")
    name = row.name
    db.delete(row)
    log_operation(db, user, "lead", "delete", "lead", lead_id, {"name": name}, _ip(request))
    db.commit()
    return ok({"id": lead_id, "deleted": True})


# ---------------- 客户 ----------------
@router.get("/customers")
def customer_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    keyword: str = "",
    industry: str = "",
    level: str = "",
    owner_id: Optional[int] = None,
    user: User = Depends(require_perm("customer:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Customer)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Customer.name.ilike(pattern), Customer.code.ilike(pattern), Customer.region.ilike(pattern)))
    if industry:
        query = query.filter(Customer.industry == industry)
    if level:
        query = query.filter(Customer.level == level)
    if owner_id is not None:
        query = query.filter(Customer.owner_id == owner_id)
    query = _scope_query(query, Customer, user)
    query = query.order_by(Customer.updated_at.desc(), Customer.id.desc())
    items, total = _paginate(query, page, page_size)
    return ok(page_data([customer_dict(row) for row in items], page, page_size, total))


@router.get("/customers/check-duplicate")
def customer_check_duplicate(
    name: str = Query(..., min_length=1, max_length=128),
    user: User = Depends(require_perm("customer:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).filter(Customer.name.ilike(f"%{name.strip()}%"))
    query = _scope_query(query, Customer, user)
    rows = query.order_by(Customer.id.desc()).limit(5).all()
    return ok({"items": [customer_dict(row) for row in rows]})


@router.post("/customers")
def customer_create(payload: CustomerIn, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    data = payload.model_dump()
    data["owner_id"] = _resolve_owner(db, user, payload.owner_id)
    row = Customer(code=gen_code(db, Customer, "code", "CUS"), created_by=user.id, **data)
    db.add(row)
    db.flush()
    log_operation(db, user, "customer", "create", "customer", row.id, {"name": row.name}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(customer_dict(row))


@router.put("/customers/{customer_id}")
def customer_update(customer_id: int, payload: CustomerUpdate, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Customer, customer_id, user, "客户")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and not (data["name"] or "").strip():
        raise AppError("客户名称不能为空", "VALIDATION_ERROR", 400)
    if "owner_id" in data:
        if owner_scope_id(user) is not None and data["owner_id"] != user.id:
            raise AppError("无权限转移客户给其他负责人", "FORBIDDEN", 403)
        data["owner_id"] = _resolve_owner(db, user, data["owner_id"])
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, user, "customer", "update", "customer", row.id, {"fields": list(data.keys())}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(customer_dict(row))


@router.post("/customers/{customer_id}/transfer")
def customer_transfer(customer_id: int, payload: TransferIn, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    if owner_scope_id(user) is not None:
        raise AppError("无权限转移客户", "FORBIDDEN", 403)
    row = _get_scoped(db, Customer, customer_id, user, "客户")
    row.owner_id = _active_user(db, payload.owner_id).id
    log_operation(db, user, "customer", "transfer", "customer", row.id, {"owner_id": row.owner_id}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(customer_dict(row))


@router.delete("/customers/{customer_id}")
def customer_delete(customer_id: int, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Customer, customer_id, user, "客户")
    if db.query(Opportunity).filter(Opportunity.customer_id == customer_id).first() or db.query(Contract).filter(Contract.customer_id == customer_id).first():
        raise AppError("该客户存在关联商机或合同，无法删除", "CONFLICT", 409)
    name = row.name
    db.delete(row)
    log_operation(db, user, "customer", "delete", "customer", customer_id, {"name": name}, _ip(request))
    db.commit()
    return ok({"id": customer_id, "deleted": True})


# ---------------- 联系人 ----------------
def _customer_for_contact(db: Session, customer_id: int, user: User) -> Customer:
    return _can_access_customer(db, customer_id, user)


def _contact_scoped(db: Session, contact_id: int, user: User) -> Contact:
    row = db.get(Contact, contact_id)
    if row is None:
        raise AppError("联系人不存在", "NOT_FOUND", 404)
    _can_access_customer(db, row.customer_id, user)
    return row


@router.get("/customers/{customer_id}/detail")
def customer_detail(
    customer_id: int,
    user: User = Depends(require_perm("customer:read")),
    db: Session = Depends(get_db),
):
    customer = _get_scoped(db, Customer, customer_id, user, "客户")
    contacts = (
        db.query(Contact)
        .filter(Contact.customer_id == customer_id)
        .order_by(Contact.is_primary.desc(), Contact.id.asc())
        .all()
    )
    opportunities = (
        db.query(Opportunity)
        .filter(Opportunity.customer_id == customer_id)
        .order_by(Opportunity.updated_at.desc(), Opportunity.id.desc())
        .all()
    )
    contracts = (
        db.query(Contract)
        .filter(Contract.customer_id == customer_id)
        .order_by(Contract.updated_at.desc(), Contract.id.desc())
        .all()
    )
    opportunity_ids = [row.id for row in opportunities]
    follow_filters = [FollowUp.customer_id == customer_id]
    if opportunity_ids:
        follow_filters.append(FollowUp.opportunity_id.in_(opportunity_ids))
    followups = (
        db.query(FollowUp)
        .filter(or_(*follow_filters))
        .order_by(FollowUp.created_at.desc(), FollowUp.id.desc())
        .limit(50)
        .all()
    )
    contract_rows = []
    all_payments = []
    for contract in contracts:
        item = contract_dict(contract)
        contract_payments = sorted(contract.payments or [], key=lambda p: (p.due_date or date.max, p.id))
        item["payments"] = [payment_dict(p) for p in contract_payments]
        contract_rows.append(item)
        all_payments.extend(contract_payments)
    contract_amount = round(sum(float(c.amount or 0) for c in contracts), 2)
    received_amount = round(sum(float(p.amount or 0) for p in all_payments if p.paid_date), 2)
    open_opportunities = [o for o in opportunities if o.stage not in ("won", "lost")]
    return ok({
        "customer": customer_dict(customer),
        "contacts": [contact_dict(row) for row in contacts],
        "followups": [follow_up_dict(row) for row in followups],
        "opportunities": [opportunity_dict(row) for row in opportunities],
        "contracts": contract_rows,
        "stats": {
            "contact_count": len(contacts),
            "opportunity_count": len(opportunities),
            "open_opportunity_count": len(open_opportunities),
            "open_opportunity_amount": round(sum(float(o.amount or 0) for o in open_opportunities), 2),
            "won_opportunity_amount": round(sum(float(o.amount or 0) for o in opportunities if o.stage == "won"), 2),
            "contract_count": len(contracts),
            "contract_amount": contract_amount,
            "received_amount": received_amount,
            "unreceived_amount": round(max(0.0, contract_amount - received_amount), 2),
            "payment_count": len(all_payments),
            "overdue_payment_count": sum(1 for p in all_payments if payment_status(p) == "overdue"),
        },
    })


@router.get("/customers/{customer_id}/contacts")
def contact_list(customer_id: int, user: User = Depends(require_perm("customer:read")), db: Session = Depends(get_db)):
    _customer_for_contact(db, customer_id, user)
    rows = db.query(Contact).filter(Contact.customer_id == customer_id).order_by(Contact.is_primary.desc(), Contact.id.asc()).all()
    return ok({"items": [contact_dict(row) for row in rows]})


@router.post("/customers/{customer_id}/contacts")
def contact_create(customer_id: int, payload: ContactIn, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    _customer_for_contact(db, customer_id, user)
    if payload.is_primary:
        db.query(Contact).filter(Contact.customer_id == customer_id).update({Contact.is_primary: False})
    row = Contact(customer_id=customer_id, **payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, user, "contact", "create", "contact", row.id, {"customer_id": customer_id}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(contact_dict(row))


@router.put("/contacts/{contact_id}")
def contact_update(contact_id: int, payload: ContactUpdate, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    row = _contact_scoped(db, contact_id, user)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and not (data["name"] or "").strip():
        raise AppError("联系人姓名不能为空", "VALIDATION_ERROR", 400)
    if data.get("is_primary"):
        db.query(Contact).filter(Contact.customer_id == row.customer_id, Contact.id != row.id).update({Contact.is_primary: False})
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, user, "contact", "update", "contact", row.id, {}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(contact_dict(row))


@router.delete("/contacts/{contact_id}")
def contact_delete(contact_id: int, request: Request, user: User = Depends(require_perm("customer:write")), db: Session = Depends(get_db)):
    row = _contact_scoped(db, contact_id, user)
    db.delete(row)
    log_operation(db, user, "contact", "delete", "contact", contact_id, {}, _ip(request))
    db.commit()
    return ok({"id": contact_id, "deleted": True})


# ---------------- 跟进记录 ----------------
def _verify_follow_targets(db: Session, user: User, lead_id, customer_id, opportunity_id) -> None:
    if lead_id is not None:
        _get_scoped(db, Lead, lead_id, user, "线索")
    if customer_id is not None:
        _can_access_customer(db, customer_id, user)
    if opportunity_id is not None:
        opp = db.get(Opportunity, opportunity_id)
        if opp is None:
            raise AppError("商机不存在", "NOT_FOUND", 404)
        _can_access_customer(db, opp.customer_id, user)


@router.get("/follow-ups")
def follow_up_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    keyword: str = "",
    lead_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    opportunity_id: Optional[int] = None,
    method: str = "",
    owner_id: Optional[int] = None,
    user: User = Depends(require_perm("followup:read")),
    db: Session = Depends(get_db),
):
    query = db.query(FollowUp)
    if keyword.strip():
        query = query.filter(FollowUp.content.ilike(f"%{keyword.strip()}%"))
    if lead_id is not None:
        query = query.filter(FollowUp.lead_id == lead_id)
    if customer_id is not None:
        query = query.filter(FollowUp.customer_id == customer_id)
    if opportunity_id is not None:
        query = query.filter(FollowUp.opportunity_id == opportunity_id)
    if method:
        query = query.filter(FollowUp.method == method)
    if owner_id is not None:
        query = query.filter(FollowUp.owner_id == owner_id)
    query = _scope_query(query, FollowUp, user)
    query = query.order_by(FollowUp.created_at.desc(), FollowUp.id.desc())
    items, total = _paginate(query, page, page_size)
    return ok(page_data([follow_up_dict(row) for row in items], page, page_size, total))


@router.post("/follow-ups")
def follow_up_create(payload: FollowUpIn, request: Request, user: User = Depends(require_perm("followup:write")), db: Session = Depends(get_db)):
    if not any([payload.lead_id, payload.customer_id, payload.opportunity_id]):
        raise AppError("请至少关联线索、客户或商机之一", "VALIDATION_ERROR", 400)
    _verify_follow_targets(db, user, payload.lead_id, payload.customer_id, payload.opportunity_id)
    row = FollowUp(owner_id=user.id, created_by=user.id, **payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, user, "followup", "create", "follow_up", row.id, {}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(follow_up_dict(row))


@router.put("/follow-ups/{follow_up_id}")
def follow_up_update(follow_up_id: int, payload: FollowUpUpdate, request: Request, user: User = Depends(require_perm("followup:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, FollowUp, follow_up_id, user, "跟进记录")
    data = payload.model_dump(exclude_unset=True)
    _verify_follow_targets(db, user, data.get("lead_id", row.lead_id), data.get("customer_id", row.customer_id), data.get("opportunity_id", row.opportunity_id))
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, user, "followup", "update", "follow_up", row.id, {}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(follow_up_dict(row))


@router.delete("/follow-ups/{follow_up_id}")
def follow_up_delete(follow_up_id: int, request: Request, user: User = Depends(require_perm("followup:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, FollowUp, follow_up_id, user, "跟进记录")
    db.delete(row)
    log_operation(db, user, "followup", "delete", "follow_up", follow_up_id, {}, _ip(request))
    db.commit()
    return ok({"id": follow_up_id, "deleted": True})


# ---------------- 商机 ----------------
@router.get("/opportunities")
def opportunity_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    keyword: str = "",
    stage: str = "",
    customer_id: Optional[int] = None,
    owner_id: Optional[int] = None,
    user: User = Depends(require_perm("opportunity:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Opportunity)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Opportunity.name.ilike(pattern), Opportunity.code.ilike(pattern)))
    if stage:
        query = query.filter(Opportunity.stage == stage)
    if customer_id is not None:
        query = query.filter(Opportunity.customer_id == customer_id)
    if owner_id is not None:
        query = query.filter(Opportunity.owner_id == owner_id)
    query = _scope_query(query, Opportunity, user)
    query = query.order_by(Opportunity.updated_at.desc(), Opportunity.id.desc())
    items, total = _paginate(query, page, page_size)
    return ok(page_data([opportunity_dict(row) for row in items], page, page_size, total))


@router.post("/opportunities")
def opportunity_create(payload: OpportunityIn, request: Request, user: User = Depends(require_perm("opportunity:write")), db: Session = Depends(get_db)):
    _ensure_dict(payload.stage, OPPORTUNITY_STAGES, "商机阶段")
    _can_access_customer(db, payload.customer_id, user)
    data = payload.model_dump()
    data["owner_id"] = _resolve_owner(db, user, payload.owner_id)
    row = Opportunity(code=gen_code(db, Opportunity, "code", "OP"), created_by=user.id, **data)
    db.add(row)
    db.flush()
    log_operation(db, user, "opportunity", "create", "opportunity", row.id, {"name": row.name}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(opportunity_dict(row))


@router.put("/opportunities/{opportunity_id}")
def opportunity_update(opportunity_id: int, payload: OpportunityUpdate, request: Request, user: User = Depends(require_perm("opportunity:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Opportunity, opportunity_id, user, "商机")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and not (data["name"] or "").strip():
        raise AppError("商机名称不能为空", "VALIDATION_ERROR", 400)
    if "stage" in data:
        _ensure_dict(data["stage"], OPPORTUNITY_STAGES, "商机阶段")
    if "customer_id" in data:
        _can_access_customer(db, data["customer_id"], user)
    if "owner_id" in data:
        if owner_scope_id(user) is not None and data["owner_id"] != user.id:
            raise AppError("无权限分配商机给其他负责人", "FORBIDDEN", 403)
        data["owner_id"] = _resolve_owner(db, user, data["owner_id"])
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, user, "opportunity", "update", "opportunity", row.id, {"fields": list(data.keys())}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(opportunity_dict(row))


@router.delete("/opportunities/{opportunity_id}")
def opportunity_delete(opportunity_id: int, request: Request, user: User = Depends(require_perm("opportunity:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Opportunity, opportunity_id, user, "商机")
    name = row.name
    db.delete(row)
    log_operation(db, user, "opportunity", "delete", "opportunity", opportunity_id, {"name": name}, _ip(request))
    db.commit()
    return ok({"id": opportunity_id, "deleted": True})


# ---------------- 合同 ----------------
@router.get("/contracts")
def contract_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    keyword: str = "",
    status: str = "",
    customer_id: Optional[int] = None,
    owner_id: Optional[int] = None,
    user: User = Depends(require_perm("contract:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Contract)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Contract.contract_no.ilike(pattern), Contract.name.ilike(pattern)))
    if status:
        query = query.filter(Contract.status == status)
    if customer_id is not None:
        query = query.filter(Contract.customer_id == customer_id)
    if owner_id is not None:
        query = query.filter(Contract.owner_id == owner_id)
    query = _scope_query(query, Contract, user)
    query = query.order_by(Contract.updated_at.desc(), Contract.id.desc())
    items, total = _paginate(query, page, page_size)
    return ok(page_data([contract_dict(row) for row in items], page, page_size, total))


@router.post("/contracts")
def contract_create(payload: ContractIn, request: Request, user: User = Depends(require_perm("contract:write")), db: Session = Depends(get_db)):
    _ensure_dict(payload.status, CONTRACT_STATUSES, "合同状态")
    _can_access_customer(db, payload.customer_id, user)
    contract_no = payload.contract_no.strip() or gen_code(db, Contract, "contract_no", "HT")
    if db.query(Contract).filter(Contract.contract_no == contract_no).first():
        raise AppError("合同编号已存在", "CONFLICT", 409)
    data = payload.model_dump()
    data["contract_no"] = contract_no
    data["owner_id"] = _resolve_owner(db, user, payload.owner_id)
    row = Contract(created_by=user.id, **data)
    db.add(row)
    db.flush()
    log_operation(db, user, "contract", "create", "contract", row.id, {"contract_no": row.contract_no}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(contract_dict(row))


@router.put("/contracts/{contract_id}")
def contract_update(contract_id: int, payload: ContractUpdate, request: Request, user: User = Depends(require_perm("contract:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Contract, contract_id, user, "合同")
    data = payload.model_dump(exclude_unset=True)
    if "status" in data:
        _ensure_dict(data["status"], CONTRACT_STATUSES, "合同状态")
    if "customer_id" in data:
        _can_access_customer(db, data["customer_id"], user)
    if "contract_no" in data:
        number = (data["contract_no"] or "").strip()
        if not number:
            raise AppError("合同编号不能为空", "VALIDATION_ERROR", 400)
        duplicate = db.query(Contract).filter(Contract.contract_no == number, Contract.id != contract_id).first()
        if duplicate:
            raise AppError("合同编号已存在", "CONFLICT", 409)
        data["contract_no"] = number
    if "owner_id" in data:
        if owner_scope_id(user) is not None and data["owner_id"] != user.id:
            raise AppError("无权限分配合同给其他负责人", "FORBIDDEN", 403)
        data["owner_id"] = _resolve_owner(db, user, data["owner_id"])
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, user, "contract", "update", "contract", row.id, {"fields": list(data.keys())}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(contract_dict(row))


@router.delete("/contracts/{contract_id}")
def contract_delete(contract_id: int, request: Request, user: User = Depends(require_perm("contract:write")), db: Session = Depends(get_db)):
    row = _get_scoped(db, Contract, contract_id, user, "合同")
    number = row.contract_no
    db.delete(row)
    log_operation(db, user, "contract", "delete", "contract", contract_id, {"contract_no": number}, _ip(request))
    db.commit()
    return ok({"id": contract_id, "deleted": True})


# ---------------- 回款 ----------------
def _contract_scoped(db: Session, contract_id: int, user: User) -> Contract:
    row = db.get(Contract, contract_id)
    if row is None:
        raise AppError("合同不存在", "NOT_FOUND", 404)
    scope = owner_scope_id(user)
    if scope is not None and row.owner_id != scope:
        raise AppError("无权访问该合同", "FORBIDDEN", 403)
    return row


@router.get("/payments")
def payment_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    contract_id: Optional[int] = None,
    keyword: str = "",
    user: User = Depends(require_perm("payment:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Payment).join(Contract, Payment.contract_id == Contract.id)
    if contract_id is not None:
        query = query.filter(Payment.contract_id == contract_id)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Contract.contract_no.ilike(pattern), Contract.name.ilike(pattern)))
    scope = owner_scope_id(user)
    if scope is not None:
        query = query.filter(Contract.owner_id == scope)
    query = query.order_by(Payment.due_date.asc(), Payment.id.desc())
    items, total = _paginate(query, page, page_size)
    return ok(page_data([payment_dict(row) for row in items], page, page_size, total))


@router.post("/payments")
def payment_create(payload: PaymentIn, request: Request, user: User = Depends(require_perm("payment:write")), db: Session = Depends(get_db)):
    contract = _contract_scoped(db, payload.contract_id, user)
    row = Payment(created_by=user.id, **payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, user, "payment", "create", "payment", row.id, {"contract_id": contract.id, "amount": row.amount}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(payment_dict(row))


@router.put("/payments/{payment_id}")
def payment_update(payment_id: int, payload: PaymentUpdate, request: Request, user: User = Depends(require_perm("payment:write")), db: Session = Depends(get_db)):
    row = db.get(Payment, payment_id)
    if row is None:
        raise AppError("回款记录不存在", "NOT_FOUND", 404)
    _contract_scoped(db, row.contract_id, user)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    log_operation(db, user, "payment", "update", "payment", row.id, {}, _ip(request))
    db.commit()
    db.refresh(row)
    return ok(payment_dict(row))


@router.delete("/payments/{payment_id}")
def payment_delete(payment_id: int, request: Request, user: User = Depends(require_perm("payment:write")), db: Session = Depends(get_db)):
    row = db.get(Payment, payment_id)
    if row is None:
        raise AppError("回款记录不存在", "NOT_FOUND", 404)
    _contract_scoped(db, row.contract_id, user)
    db.delete(row)
    log_operation(db, user, "payment", "delete", "payment", payment_id, {}, _ip(request))
    db.commit()
    return ok({"id": payment_id, "deleted": True})
