"""经营看板与报表导出接口。"""
import csv
import io
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, owner_scope_id, require_perm
from app.core.errors import AppError
from app.core.utils import utcnow
from app.models import Contract, Customer, FollowUp, Lead, Opportunity, Payment, User
from app.services import (
    contract_dict,
    follow_up_dict,
    iso,
    log_operation,
    ok,
    opportunity_dict,
    payment_dict,
    payment_status,
)

router = APIRouter(prefix="/crm/reports", tags=["reports"])


def _ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _scoped(query, model, user: User):
    scope = owner_scope_id(user)
    if scope is not None:
        query = query.filter(model.owner_id == scope)
    return query


@router.get("/summary")
def report_summary(user: User = Depends(require_perm("report:read")), db: Session = Depends(get_db)):
    today = date.today()
    month_start = datetime(today.year, today.month, 1)

    customer_q = _scoped(db.query(Customer), Customer, user)
    customers = customer_q.all()
    lead_q = _scoped(db.query(Lead), Lead, user)
    leads = lead_q.all()
    opp_q = _scoped(db.query(Opportunity), Opportunity, user)
    opportunities = opp_q.all()
    contract_q = _scoped(db.query(Contract), Contract, user)
    contracts = contract_q.all()
    contract_ids = [row.id for row in contracts]

    payments = []
    if contract_ids:
        payments = db.query(Payment).filter(Payment.contract_id.in_(contract_ids)).all()

    followup_q = _scoped(db.query(FollowUp), FollowUp, user)
    followups = followup_q.order_by(FollowUp.created_at.desc(), FollowUp.id.desc()).limit(6).all()

    lead_by_status: Dict[str, int] = {}
    for row in leads:
        lead_by_status[row.status] = lead_by_status.get(row.status, 0) + 1
    opp_by_stage: Dict[str, int] = {}
    opp_amount_by_stage: Dict[str, float] = {}
    for row in opportunities:
        opp_by_stage[row.stage] = opp_by_stage.get(row.stage, 0) + 1
        opp_amount_by_stage[row.stage] = round(opp_amount_by_stage.get(row.stage, 0) + float(row.amount or 0), 2)

    paid_amount = round(sum(float(p.amount or 0) for p in payments if p.paid_date), 2)
    contract_amount = round(sum(float(c.amount or 0) for c in contracts), 2)
    pending_payments = [p for p in payments if payment_status(p) in ("pending", "overdue")]
    overdue_payments = [p for p in payments if payment_status(p) == "overdue"]

    now = utcnow()
    due_soon_end = today + timedelta(days=7)
    followup_todo_q = _scoped(db.query(FollowUp), FollowUp, user).filter(
        FollowUp.next_follow_at.isnot(None),
        FollowUp.next_follow_at <= now + timedelta(days=1),
    )
    due_followups = followup_todo_q.order_by(FollowUp.next_follow_at.asc(), FollowUp.id.asc()).limit(5).all()
    due_followup_count = followup_todo_q.order_by(None).count()

    due_payment_rows = sorted(
        [p for p in pending_payments if p.due_date and p.due_date <= due_soon_end],
        key=lambda p: (p.due_date or date.max, p.id),
    )
    due_opportunities = sorted(
        [
            o for o in opportunities
            if o.stage not in ("won", "lost") and o.expected_close_date and o.expected_close_date <= today + timedelta(days=14)
        ],
        key=lambda o: (o.expected_close_date or date.max, o.id),
    )
    todo_payments = [payment_dict(p) for p in due_payment_rows[:5]]
    todo_opportunities = [opportunity_dict(o) for o in due_opportunities[:5]]

    return ok({
        "customer_total": len(customers),
        "customer_new_this_month": sum(1 for c in customers if c.created_at and c.created_at >= month_start),
        "lead_total": len(leads),
        "lead_open": sum(1 for l in leads if l.status in ("new", "following")),
        "lead_converted": sum(1 for l in leads if l.status == "converted"),
        "opportunity_total": len(opportunities),
        "opportunity_amount": round(sum(float(o.amount or 0) for o in opportunities), 2),
        "opportunity_won_amount": round(sum(float(o.amount or 0) for o in opportunities if o.stage == "won"), 2),
        "opportunity_won_count": sum(1 for o in opportunities if o.stage == "won"),
        "contract_total": len(contracts),
        "contract_amount": contract_amount,
        "received_amount": paid_amount,
        "unreceived_amount": round(max(0.0, contract_amount - paid_amount), 2),
        "pending_payment_count": len(pending_payments),
        "overdue_payment_count": len(overdue_payments),
        "followup_total": followup_q.count(),
        "lead_by_status": [{"key": k, "count": v} for k, v in sorted(lead_by_status.items())],
        "opportunity_by_stage": [
            {"key": k, "count": opp_by_stage.get(k, 0), "amount": opp_amount_by_stage.get(k, 0)}
            for k in ("initial", "requirement", "proposal", "negotiation", "won", "lost")
        ],
        "todos": {
            "followups": [follow_up_dict(row) for row in due_followups],
            "payments": todo_payments,
            "opportunities": todo_opportunities,
            "counts": {
                "followups": due_followup_count,
                "payments": len(due_payment_rows),
                "opportunities": len(due_opportunities),
                "total": due_followup_count + len(due_payment_rows) + len(due_opportunities),
            },
        },
        "recent_followups": [follow_up_dict(row) for row in followups],
        "recent_payments": [payment_dict(p) for p in sorted(payments, key=lambda x: (x.due_date or date.max), reverse=True)[:5]],
        "meta": {"generated_at": iso(datetime.utcnow())},
    })


def _export_rows(db: Session, user: User, export_type: str) -> Tuple[List[str], List[List[Any]]]:
    scope = owner_scope_id(user)
    if export_type == "customers":
        rows = db.query(Customer).order_by(Customer.id.asc()).all()
        if scope is not None:
            rows = [r for r in rows if r.owner_id == scope]
        headers = ["客户编号", "客户名称", "行业", "规模", "地区", "等级", "来源", "负责人", "状态", "创建时间"]
        data = [[r.code, r.name, r.industry, r.scale, r.region, r.level, r.source, r.owner.name if r.owner else "", r.status, iso(r.created_at)] for r in rows]
        return headers, data
    if export_type == "leads":
        rows = db.query(Lead).order_by(Lead.id.asc()).all()
        if scope is not None:
            rows = [r for r in rows if r.owner_id == scope]
        headers = ["线索编号", "线索名称", "来源", "联系人", "联系电话", "意向产品", "状态", "负责人", "创建时间"]
        data = [[r.code, r.name, r.source, r.contact_name, r.contact_phone, r.product_interest, r.status, r.owner.name if r.owner else "", iso(r.created_at)] for r in rows]
        return headers, data
    if export_type == "opportunities":
        rows = db.query(Opportunity).order_by(Opportunity.id.asc()).all()
        if scope is not None:
            rows = [r for r in rows if r.owner_id == scope]
        headers = ["商机编号", "商机名称", "客户", "阶段", "金额", "预计成交日期", "负责人", "创建时间"]
        data = [[r.code, r.name, r.customer.name if r.customer else "", r.stage, float(r.amount or 0), iso(r.expected_close_date), r.owner.name if r.owner else "", iso(r.created_at)] for r in rows]
        return headers, data
    if export_type == "contracts":
        rows = db.query(Contract).order_by(Contract.id.asc()).all()
        if scope is not None:
            rows = [r for r in rows if r.owner_id == scope]
        headers = ["合同编号", "合同名称", "客户", "合同金额", "已回款", "未回款", "状态", "签订日期", "负责人"]
        data = []
        for r in rows:
            d = contract_dict(r)
            data.append([d["contract_no"], d["name"], d["customer_name"], d["amount"], d["paid_amount"], d["unpaid_amount"], d["status"], d["sign_date"], d["owner_name"]])
        return headers, data
    if export_type == "payments":
        query = db.query(Payment).join(Contract, Payment.contract_id == Contract.id)
        if scope is not None:
            query = query.filter(Contract.owner_id == scope)
        rows = query.order_by(Payment.id.asc()).all()
        headers = ["合同编号", "客户", "回款金额", "到期日", "回款日期", "方式", "状态", "备注"]
        data = []
        for r in rows:
            d = payment_dict(r)
            data.append([d["contract_no"], d["customer_name"], d["amount"], d["due_date"], d["paid_date"], d["method"], d["status"], d["remark"]])
        return headers, data
    raise AppError("不支持的导出类型", "VALIDATION_ERROR", 400)


def _csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def _xlsx_bytes(headers: List[str], rows: List[List[Any]], title: str) -> bytes:
    try:
        from openpyxl import Workbook
    except Exception:
        raise AppError("当前环境未安装 XLSX 导出组件", "EXPORT_UNAVAILABLE", 500)
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31] or "Sheet1"
    ws.append(headers)
    for row in rows:
        ws.append(["" if value is None else value for value in row])
    for col in ws.columns:
        longest = max((len(str(c.value or "")) for c in col), default=8)
        ws.column_dimensions[col[0].column_letter].width = min(max(longest + 2, 10), 36)
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


@router.get("/export")
def report_export(
    request: Request,
    export_type: str = Query("customers", alias="type"),
    format: str = Query("csv"),
    user: User = Depends(require_perm("report:export")),
    db: Session = Depends(get_db),
):
    if format not in ("csv", "xlsx"):
        raise AppError("导出格式仅支持 csv 或 xlsx", "VALIDATION_ERROR", 400)
    headers, rows = _export_rows(db, user, export_type)
    if format == "csv":
        content = _csv_bytes(headers, rows)
        media_type = "text/csv; charset=utf-8"
        filename = f"crm_{export_type}.csv"
    else:
        content = _xlsx_bytes(headers, rows, export_type)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"crm_{export_type}.xlsx"
    log_operation(db, user, "report", "export", "report", export_type, {"format": format}, _ip(request))
    db.commit()
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
