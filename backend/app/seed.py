"""初始化角色、管理员、字典与演示数据。"""
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.core.utils import utcnow
from app.models import (
    Contact,
    Contract,
    Customer,
    DictItem,
    FollowUp,
    Lead,
    Opportunity,
    Payment,
    Role,
    User,
)

CRM_PERMISSIONS = [
    "lead:read", "lead:write",
    "customer:read", "customer:write",
    "followup:read", "followup:write",
    "opportunity:read", "opportunity:write",
    "contract:read", "contract:write",
    "payment:read", "payment:write",
    "report:read", "report:export",
]

ROLE_DEFS = [
    {
        "code": "admin",
        "name": "系统管理员",
        "description": "拥有全部系统权限",
        "permissions": ["*"],
        "data_scope": "all",
        "is_system": True,
    },
    {
        "code": "sales_manager",
        "name": "销售主管",
        "description": "管理销售团队与全部客户数据",
        "permissions": CRM_PERMISSIONS + ["system:log"],
        "data_scope": "all",
    },
    {
        "code": "sales",
        "name": "销售人员",
        "description": "管理本人负责的客户与销售过程",
        "permissions": ["lead:read", "lead:write", "customer:read", "customer:write",
                        "followup:read", "followup:write", "opportunity:read", "opportunity:write",
                        "contract:read", "contract:write", "payment:read", "payment:write", "report:read"],
        "data_scope": "own",
    },
    {
        "code": "marketing",
        "name": "市场专员",
        "description": "负责线索录入与初步跟进",
        "permissions": ["lead:read", "lead:write", "customer:read", "followup:read", "followup:write", "report:read"],
        "data_scope": "own",
    },
    {
        "code": "viewer",
        "name": "管理层",
        "description": "查看经营数据与统计报表",
        "permissions": [p for p in CRM_PERMISSIONS if p.endswith(":read")] + ["report:export", "system:log"],
        "data_scope": "all",
    },
]

DICT_DEFS = {
    "lead_source": [
        ("官网咨询", "website"), ("客户转介绍", "referral"), ("展会活动", "exhibition"),
        ("电话咨询", "phone"), ("广告投放", "ad"), ("其他", "other"),
    ],
    "customer_industry": [
        ("制造业", "manufacturing"), ("批发零售", "retail"), ("信息技术", "it"),
        ("专业服务", "service"), ("教育培训", "education"), ("医疗健康", "medical"), ("其他", "other"),
    ],
    "customer_level": [
        ("重点客户", "key"), ("普通客户", "normal"), ("潜在客户", "potential"),
    ],
    "customer_scale": [
        ("1–20 人", "1-20"), ("21–50 人", "21-50"), ("51–200 人", "51-200"), ("200 人以上", "200+"),
    ],
    "opportunity_stage": [
        ("初步接触", "initial"), ("需求确认", "requirement"), ("方案报价", "proposal"),
        ("商务谈判", "negotiation"), ("赢单", "won"), ("输单", "lost"),
    ],
    "followup_method": [
        ("电话", "phone"), ("微信", "wechat"), ("上门拜访", "visit"), ("邮件", "email"), ("其他", "other"),
    ],
    "payment_method": [
        ("银行转账", "bank"), ("现金", "cash"), ("扫码/线上", "online"), ("其他", "other"),
    ],
}


def seed_rbac(db: Session) -> dict:
    roles = {}
    for spec in ROLE_DEFS:
        role = db.query(Role).filter(Role.code == spec["code"]).first()
        if role is None:
            role = Role(code=spec["code"], name=spec["name"])
            db.add(role)
        role.name = spec["name"]
        role.description = spec["description"]
        role.permissions = list(spec["permissions"])
        role.data_scope = spec["data_scope"]
        role.is_system = bool(spec.get("is_system", False))
        db.flush()
        roles[role.code] = role
    return roles


def ensure_user(db: Session, username: str, name: str, role: Role, password: str) -> User:
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        user = User(
            username=username,
            password_hash=hash_password(password),
            name=name,
            role_id=role.id,
            status="active",
        )
        db.add(user)
        db.flush()
    return user


def seed_dicts(db: Session) -> None:
    for category, items in DICT_DEFS.items():
        existing = {row.value for row in db.query(DictItem).filter(DictItem.category == category).all()}
        for index, (label, value) in enumerate(items, start=1):
            if value in existing:
                continue
            db.add(DictItem(category=category, label=label, value=value, sort_order=index, enabled=True))


def seed_demo(db: Session, admin: User, manager: User, sales: User) -> None:
    if db.query(Customer).first() is not None or db.query(Lead).first() is not None:
        return
    now = utcnow()
    today = date.today()

    customers = [
        Customer(code="CUS20260001", name="北京星辰智造有限公司", industry="manufacturing", scale="51-200",
                 region="北京", level="key", source="referral", tags=["重点跟进", "老客户"],
                 owner_id=sales.id, remark="重点制造业客户，关注销售过程管理。", created_by=admin.id),
        Customer(code="CUS20260002", name="华东云联信息技术有限公司", industry="it", scale="21-50",
                 region="上海", level="normal", source="website", tags=["新客户"],
                 owner_id=sales.id, remark="首次采购 CRM，预算待确认。", created_by=admin.id),
        Customer(code="CUS20260003", name="杭州优选商贸有限公司", industry="retail", scale="1-20",
                 region="杭州", level="potential", source="exhibition", tags=["展会线索"],
                 owner_id=manager.id, remark="从展会获取的潜在客户。", created_by=manager.id),
    ]
    db.add_all(customers)
    db.flush()

    contacts = [
        Contact(customer_id=customers[0].id, name="张经理", position="销售总监", phone="13800001001",
                email="zhang@example.com", is_primary=True, remark="主要决策人"),
        Contact(customer_id=customers[0].id, name="李助理", position="销售助理", phone="13800001002",
                email="li@example.com", is_primary=False),
        Contact(customer_id=customers[1].id, name="王总", position="总经理", phone="13800002001",
                email="wang@example.com", wechat="wang_cloud", is_primary=True),
        Contact(customer_id=customers[2].id, name="陈女士", position="采购负责人", phone="13800003001",
                is_primary=True),
    ]
    db.add_all(contacts)

    leads = [
        Lead(code="LD20260001", name="苏州精密机械线索", source="website", contact_name="赵先生",
             contact_phone="13900001001", product_interest="CRM 一期标准版", status="new",
             owner_id=sales.id, remark="官网表单咨询，待首次联系。", created_by=sales.id),
        Lead(code="LD20260002", name="宁波海川贸易线索", source="exhibition", contact_name="周女士",
             contact_phone="13900001002", product_interest="客户与商机管理", status="following",
             owner_id=manager.id, remark="展会现场沟通，计划下周演示。", created_by=manager.id,
             next_follow_at=now + timedelta(days=3)),
        Lead(code="LD20260003", name="成都启航教育线索", source="referral", contact_name="刘老师",
             contact_phone="13900001003", product_interest="线索与跟进管理", status="following",
             owner_id=sales.id, remark="老客户推荐，需求较明确。", created_by=sales.id,
             next_follow_at=now + timedelta(days=5)),
    ]
    db.add_all(leads)
    db.flush()

    opportunities = [
        Opportunity(code="OP20260001", name="星辰智造 CRM 一期项目", customer_id=customers[0].id,
                    stage="proposal", amount=120000, expected_close_date=today + timedelta(days=20),
                    owner_id=sales.id, remark="已完成初步方案，等待客户反馈。", created_by=sales.id),
        Opportunity(code="OP20260002", name="云联信息客户管理升级", customer_id=customers[1].id,
                    stage="requirement", amount=68000, expected_close_date=today + timedelta(days=35),
                    owner_id=sales.id, remark="需求调研中。", created_by=sales.id),
    ]
    db.add_all(opportunities)
    db.flush()

    contracts = [
        Contract(contract_no="HT20260001", name="星辰智造 CRM 一期开发合同", customer_id=customers[0].id,
                 opportunity_id=opportunities[0].id, amount=120000, sign_date=today - timedelta(days=10),
                 status="active", owner_id=sales.id, remark="按里程碑付款。", created_by=admin.id),
    ]
    db.add_all(contracts)
    db.flush()

    payments = [
        Payment(contract_id=contracts[0].id, amount=36000, due_date=today - timedelta(days=5),
                paid_date=today - timedelta(days=5), method="bank", remark="首付款", created_by=sales.id),
        Payment(contract_id=contracts[0].id, amount=48000, due_date=today + timedelta(days=20),
                method="bank", remark="方案确认款（计划）", created_by=sales.id),
        Payment(contract_id=contracts[0].id, amount=36000, due_date=today + timedelta(days=60),
                method="bank", remark="验收尾款（计划）", created_by=sales.id),
    ]
    db.add_all(payments)

    followups = [
        FollowUp(customer_id=customers[0].id, opportunity_id=opportunities[0].id, method="visit",
                 content="上门沟通一期功能范围，客户确认线索、客户、商机和合同回款为重点。",
                 next_follow_at=now + timedelta(days=2), owner_id=sales.id, created_by=sales.id),
        FollowUp(customer_id=customers[1].id, opportunity_id=opportunities[1].id, method="phone",
                 content="电话确认客户规模和部署方式，客户倾向私有化部署。",
                 next_follow_at=now + timedelta(days=4), owner_id=sales.id, created_by=sales.id),
        FollowUp(lead_id=leads[1].id, method="wechat",
                 content="添加微信并发送产品简介，客户希望安排线上演示。",
                 next_follow_at=now + timedelta(days=3), owner_id=manager.id, created_by=manager.id),
    ]
    db.add_all(followups)


def seed() -> None:
    from app.core.db import SessionLocal

    db = SessionLocal()
    try:
        roles = seed_rbac(db)
        admin = ensure_user(
            db, settings.seed_admin_username, settings.seed_admin_name,
            roles["admin"], settings.seed_admin_password,
        )
        manager = admin
        sales = admin
        if settings.seed_demo_data:
            manager = ensure_user(db, "manager", "销售主管", roles["sales_manager"], settings.seed_admin_password)
            sales = ensure_user(db, "sales", "销售人员", roles["sales"], settings.seed_admin_password)
            seed_dicts(db)
            seed_demo(db, admin, manager, sales)
        else:
            seed_dicts(db)
        db.commit()
    finally:
        db.close()
