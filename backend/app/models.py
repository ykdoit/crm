"""CRM 数据实体。"""
from datetime import date, datetime
from typing import Any, List, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.utils import utcnow


class Role(Base):
    __tablename__ = "crm_role"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(255), default="")
    permissions: Mapped[List[str]] = mapped_column(JSON, default=list)
    data_scope: Mapped[str] = mapped_column(String(16), default="own")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    users: Mapped[List["User"]] = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "crm_user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(64), default="")
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    role_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_role.id"), nullable=True, index=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    role: Mapped[Optional[Role]] = relationship("Role", back_populates="users", lazy="joined")


class Lead(Base):
    __tablename__ = "crm_lead"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    source: Mapped[str] = mapped_column(String(64), default="")
    contact_name: Mapped[str] = mapped_column(String(64), default="")
    contact_phone: Mapped[str] = mapped_column(String(32), default="")
    product_interest: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True, index=True)
    remark: Mapped[str] = mapped_column(Text, default="")
    next_follow_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    converted_customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_customer.id"), nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    owner: Mapped[Optional[User]] = relationship("User", foreign_keys=[owner_id], lazy="joined")


class Customer(Base):
    __tablename__ = "crm_customer"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    industry: Mapped[str] = mapped_column(String(64), default="")
    scale: Mapped[str] = mapped_column(String(64), default="")
    region: Mapped[str] = mapped_column(String(64), default="")
    level: Mapped[str] = mapped_column(String(16), default="normal")
    source: Mapped[str] = mapped_column(String(64), default="")
    tags: Mapped[List[str]] = mapped_column(JSON, default=list)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True, index=True)
    remark: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    owner: Mapped[Optional[User]] = relationship("User", foreign_keys=[owner_id], lazy="joined")
    contacts: Mapped[List["Contact"]] = relationship(
        "Contact", back_populates="customer", cascade="all, delete-orphan", lazy="selectin"
    )


class Contact(Base):
    __tablename__ = "crm_contact"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("crm_customer.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    position: Mapped[str] = mapped_column(String(64), default="")
    phone: Mapped[str] = mapped_column(String(32), default="")
    email: Mapped[str] = mapped_column(String(128), default="")
    wechat: Mapped[str] = mapped_column(String(64), default="")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    remark: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    customer: Mapped[Customer] = relationship("Customer", back_populates="contacts")


class FollowUp(Base):
    __tablename__ = "crm_follow_up"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lead_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_lead.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_customer.id", ondelete="SET NULL"), nullable=True, index=True)
    opportunity_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_opportunity.id", ondelete="SET NULL"), nullable=True, index=True)
    method: Mapped[str] = mapped_column(String(16), default="phone")
    content: Mapped[str] = mapped_column(Text, default="")
    next_follow_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True, index=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    lead: Mapped[Optional[Lead]] = relationship("Lead", lazy="joined")
    customer: Mapped[Optional[Customer]] = relationship("Customer", lazy="joined")
    opportunity: Mapped[Optional["Opportunity"]] = relationship("Opportunity", lazy="joined")
    owner: Mapped[Optional[User]] = relationship("User", foreign_keys=[owner_id], lazy="joined")


class Opportunity(Base):
    __tablename__ = "crm_opportunity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("crm_customer.id"), index=True)
    stage: Mapped[str] = mapped_column(String(16), default="initial", index=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    expected_close_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True, index=True)
    loss_reason: Mapped[str] = mapped_column(String(255), default="")
    remark: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    customer: Mapped[Customer] = relationship("Customer", lazy="joined")
    owner: Mapped[Optional[User]] = relationship("User", foreign_keys=[owner_id], lazy="joined")


class Contract(Base):
    __tablename__ = "crm_contract"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_no: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    customer_id: Mapped[int] = mapped_column(ForeignKey("crm_customer.id"), index=True)
    opportunity_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_opportunity.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    sign_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True, index=True)
    remark: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    customer: Mapped[Customer] = relationship("Customer", lazy="joined")
    owner: Mapped[Optional[User]] = relationship("User", foreign_keys=[owner_id], lazy="joined")
    payments: Mapped[List["Payment"]] = relationship(
        "Payment", back_populates="contract", cascade="all, delete-orphan", lazy="selectin"
    )


class Payment(Base):
    __tablename__ = "crm_payment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("crm_contract.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    paid_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    method: Mapped[str] = mapped_column(String(32), default="")
    remark: Mapped[str] = mapped_column(String(255), default="")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    contract: Mapped[Contract] = relationship("Contract", back_populates="payments")


class DictItem(Base):
    __tablename__ = "crm_dict_item"
    __table_args__ = (UniqueConstraint("category", "value", name="uq_crm_dict_category_value"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    label: Mapped[str] = mapped_column(String(64))
    value: Mapped[str] = mapped_column(String(64))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class OperationLog(Base):
    __tablename__ = "crm_operation_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_user.id"), nullable=True, index=True)
    username: Mapped[str] = mapped_column(String(64), default="", index=True)
    module: Mapped[str] = mapped_column(String(32), default="", index=True)
    action: Mapped[str] = mapped_column(String(64), default="", index=True)
    target_type: Mapped[str] = mapped_column(String(32), default="")
    target_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    detail: Mapped[Any] = mapped_column(JSON, default=dict)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
