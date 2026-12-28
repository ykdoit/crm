"""请求数据模型。"""
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    account: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class LeadIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    source: str = Field(default="", max_length=64)
    contact_name: str = Field(default="", max_length=64)
    contact_phone: str = Field(default="", max_length=32)
    product_interest: str = Field(default="", max_length=255)
    status: str = Field(default="new", max_length=16)
    owner_id: Optional[int] = None
    remark: str = ""
    next_follow_at: Optional[datetime] = None


class LeadUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    source: Optional[str] = Field(default=None, max_length=64)
    contact_name: Optional[str] = Field(default=None, max_length=64)
    contact_phone: Optional[str] = Field(default=None, max_length=32)
    product_interest: Optional[str] = Field(default=None, max_length=255)
    status: Optional[str] = Field(default=None, max_length=16)
    owner_id: Optional[int] = None
    remark: Optional[str] = None
    next_follow_at: Optional[datetime] = None


class AssignIn(BaseModel):
    owner_id: int


class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    industry: str = Field(default="", max_length=64)
    scale: str = Field(default="", max_length=64)
    region: str = Field(default="", max_length=64)
    level: str = Field(default="normal", max_length=16)
    source: str = Field(default="", max_length=64)
    tags: List[str] = Field(default_factory=list)
    owner_id: Optional[int] = None
    remark: str = ""
    status: str = Field(default="active", max_length=16)


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    industry: Optional[str] = Field(default=None, max_length=64)
    scale: Optional[str] = Field(default=None, max_length=64)
    region: Optional[str] = Field(default=None, max_length=64)
    level: Optional[str] = Field(default=None, max_length=16)
    source: Optional[str] = Field(default=None, max_length=64)
    tags: Optional[List[str]] = None
    owner_id: Optional[int] = None
    remark: Optional[str] = None
    status: Optional[str] = Field(default=None, max_length=16)


class TransferIn(BaseModel):
    owner_id: int


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    position: str = Field(default="", max_length=64)
    phone: str = Field(default="", max_length=32)
    email: str = Field(default="", max_length=128)
    wechat: str = Field(default="", max_length=64)
    is_primary: bool = False
    remark: str = Field(default="", max_length=255)


class ContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    position: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    email: Optional[str] = Field(default=None, max_length=128)
    wechat: Optional[str] = Field(default=None, max_length=64)
    is_primary: Optional[bool] = None
    remark: Optional[str] = Field(default=None, max_length=255)


class FollowUpIn(BaseModel):
    lead_id: Optional[int] = None
    customer_id: Optional[int] = None
    opportunity_id: Optional[int] = None
    method: str = Field(default="phone", max_length=16)
    content: str = ""
    next_follow_at: Optional[datetime] = None


class FollowUpUpdate(BaseModel):
    lead_id: Optional[int] = None
    customer_id: Optional[int] = None
    opportunity_id: Optional[int] = None
    method: Optional[str] = Field(default=None, max_length=16)
    content: Optional[str] = None
    next_follow_at: Optional[datetime] = None


class OpportunityIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    customer_id: int
    stage: str = Field(default="initial", max_length=16)
    amount: float = Field(default=0, ge=0)
    expected_close_date: Optional[date] = None
    owner_id: Optional[int] = None
    loss_reason: str = Field(default="", max_length=255)
    remark: str = ""


class OpportunityUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    customer_id: Optional[int] = None
    stage: Optional[str] = Field(default=None, max_length=16)
    amount: Optional[float] = Field(default=None, ge=0)
    expected_close_date: Optional[date] = None
    owner_id: Optional[int] = None
    loss_reason: Optional[str] = Field(default=None, max_length=255)
    remark: Optional[str] = None


class ContractIn(BaseModel):
    contract_no: str = Field(default="", max_length=64)
    name: str = Field(default="", max_length=160)
    customer_id: int
    opportunity_id: Optional[int] = None
    amount: float = Field(default=0, ge=0)
    sign_date: Optional[date] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str = Field(default="draft", max_length=16)
    owner_id: Optional[int] = None
    remark: str = ""


class ContractUpdate(BaseModel):
    contract_no: Optional[str] = Field(default=None, max_length=64)
    name: Optional[str] = Field(default=None, max_length=160)
    customer_id: Optional[int] = None
    opportunity_id: Optional[int] = None
    amount: Optional[float] = Field(default=None, ge=0)
    sign_date: Optional[date] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = Field(default=None, max_length=16)
    owner_id: Optional[int] = None
    remark: Optional[str] = None


class PaymentIn(BaseModel):
    contract_id: int
    amount: float = Field(gt=0)
    due_date: Optional[date] = None
    paid_date: Optional[date] = None
    method: str = Field(default="", max_length=32)
    remark: str = Field(default="", max_length=255)


class PaymentUpdate(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    due_date: Optional[date] = None
    paid_date: Optional[date] = None
    method: Optional[str] = Field(default=None, max_length=32)
    remark: Optional[str] = Field(default=None, max_length=255)


class UserIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    name: str = Field(default="", max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    status: str = Field(default="active", max_length=16)
    role_id: Optional[int] = None


class UserUpdate(BaseModel):
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    name: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    status: Optional[str] = Field(default=None, max_length=16)
    role_id: Optional[int] = None


class RoleIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=255)
    permissions: List[str] = Field(default_factory=list)
    data_scope: str = Field(default="own", max_length=16)


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=255)
    permissions: Optional[List[str]] = None
    data_scope: Optional[str] = Field(default=None, max_length=16)


class DictIn(BaseModel):
    category: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=64)
    value: str = Field(min_length=1, max_length=64)
    sort_order: int = 0
    enabled: bool = True


class DictUpdate(BaseModel):
    category: Optional[str] = Field(default=None, max_length=64)
    label: Optional[str] = Field(default=None, max_length=64)
    value: Optional[str] = Field(default=None, max_length=64)
    sort_order: Optional[int] = None
    enabled: Optional[bool] = None
