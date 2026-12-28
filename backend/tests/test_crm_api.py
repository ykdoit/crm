"""CRM 后端接口测试：在独立临时数据库中执行。"""
import atexit
import os
import secrets
import shutil
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="crm-test-"))
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
os.environ["DATA_DIR"] = str(tmp)
os.environ["DATABASE_URL"] = f"sqlite:///{tmp / 'crm-test.db'}"
os.environ["SEED_DEMO_DATA"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402


def data_of(resp, code=200):
    assert resp.status_code == code, (resp.request.method, resp.request.url, resp.status_code, resp.text)
    body = resp.json()
    assert body["code"] == "OK", body
    return body["data"]


def login(client, account, password):
    data = data_of(client.post("/api/v1/auth/login", json={"account": account, "password": password}))
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def main():
    sales_password = f"Sales{secrets.token_hex(4)}9"
    wrong_password = f"Wrong{secrets.token_hex(4)}9"
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.post("/api/v1/auth/login", json={"account": settings.seed_admin_username, "password": wrong_password}).status_code == 401

        admin, admin_user = login(client, settings.seed_admin_username, settings.seed_admin_password)
        assert admin_user["role_code"] == "admin" and "*" in admin_user["permissions"]
        assert data_of(client.get("/api/v1/auth/me", headers=admin))["username"] == settings.seed_admin_username

        # 元数据与系统管理
        meta = data_of(client.get("/api/v1/crm/meta", headers=admin))
        assert meta["owners"] and "customer_industry" in meta["dicts"]

        roles = data_of(client.get("/api/v1/admin/roles", headers=admin))["items"]
        sales_role = next(r for r in roles if r["code"] == "sales")
        user = data_of(client.post("/api/v1/admin/users", headers=admin, json={
            "username": "sales_alice", "password": sales_password, "name": "Alice",
            "role_id": sales_role["id"],
        }), code=200)
        assert user["role_code"] == "sales" and user["data_scope"] == "own"

        # 客户 + 联系人 + 查重
        customer = data_of(client.post("/api/v1/crm/customers", headers=admin, json={
            "name": "测试客户有限公司", "industry": "it", "scale": "21-50", "region": "北京",
            "level": "key", "source": "website", "tags": ["测试"], "owner_id": user["id"],
        }))
        assert customer["code"].startswith("CUS") and customer["owner_id"] == user["id"]
        dup = data_of(client.get("/api/v1/crm/customers/check-duplicate", params={"name": "测试客户"}, headers=admin))
        assert any(item["id"] == customer["id"] for item in dup["items"])
        contact = data_of(client.post(f"/api/v1/crm/customers/{customer['id']}/contacts", headers=admin, json={
            "name": "王联系人", "position": "经理", "phone": "13800000001", "is_primary": True,
        }))
        assert contact["is_primary"] is True
        contact2 = data_of(client.post(f"/api/v1/crm/customers/{customer['id']}/contacts", headers=admin, json={
            "name": "李联系人", "is_primary": True,
        }))
        contacts = data_of(client.get(f"/api/v1/crm/customers/{customer['id']}/contacts", headers=admin))["items"]
        assert len(contacts) == 2 and sum(1 for c in contacts if c["is_primary"]) == 1
        assert next(c for c in contacts if c["id"] == contact2["id"])["is_primary"] is True

        # 线索创建、分配、转客户
        lead = data_of(client.post("/api/v1/crm/leads", headers=admin, json={
            "name": "测试线索", "source": "website", "contact_name": "赵先生",
            "contact_phone": "13900000001", "product_interest": "CRM 一期",
        }))
        assigned = data_of(client.post(f"/api/v1/crm/leads/{lead['id']}/assign", headers=admin, json={"owner_id": user["id"]}))
        assert assigned["owner_id"] == user["id"]
        converted = data_of(client.post(f"/api/v1/crm/leads/{lead['id']}/convert", headers=admin))
        assert converted["lead"]["status"] == "converted"
        converted_customer_id = converted["customer"]["id"]

        # 商机、跟进、合同、回款
        opportunity = data_of(client.post("/api/v1/crm/opportunities", headers=admin, json={
            "name": "测试商机", "customer_id": converted_customer_id, "stage": "proposal",
            "amount": 50000, "owner_id": user["id"], "expected_close_date": "2027-01-31",
        }))
        assert opportunity["code"].startswith("OP") and opportunity["customer_name"]
        followup = data_of(client.post("/api/v1/crm/follow-ups", headers=admin, json={
            "opportunity_id": opportunity["id"], "customer_id": converted_customer_id,
            "method": "phone", "content": "电话沟通需求",
        }))
        assert followup["customer_name"] == "测试线索"
        contract = data_of(client.post("/api/v1/crm/contracts", headers=admin, json={
            "name": "测试合同", "customer_id": converted_customer_id, "opportunity_id": opportunity["id"],
            "amount": 50000, "status": "active", "owner_id": user["id"], "sign_date": "2026-12-28",
        }))
        assert contract["contract_no"].startswith("HT")
        payment = data_of(client.post("/api/v1/crm/payments", headers=admin, json={
            "contract_id": contract["id"], "amount": 20000, "paid_date": "2026-12-28", "method": "bank",
        }))
        assert payment["status"] == "paid"
        pending_payment = data_of(client.post("/api/v1/crm/payments", headers=admin, json={
            "contract_id": contract["id"], "amount": 10000, "due_date": date.today().isoformat(), "method": "bank",
        }))
        assert pending_payment["status"] in ("pending", "overdue")
        contracts = data_of(client.get("/api/v1/crm/contracts", headers=admin))["items"]
        current = next(c for c in contracts if c["id"] == contract["id"])
        assert current["paid_amount"] == 20000 and current["unpaid_amount"] == 30000
        due_followup = data_of(client.post("/api/v1/crm/follow-ups", headers=admin, json={
            "customer_id": converted_customer_id, "method": "phone", "content": "约定今日回访",
            "next_follow_at": datetime.utcnow().isoformat(timespec="seconds"),
        }))
        assert due_followup["next_follow_at"]

        # 客户 360 详情
        detail = data_of(client.get(f"/api/v1/crm/customers/{converted_customer_id}/detail", headers=admin))
        assert detail["customer"]["id"] == converted_customer_id
        assert detail["stats"]["opportunity_count"] == 1
        assert detail["stats"]["contract_amount"] == 50000 and detail["stats"]["received_amount"] == 20000
        assert detail["stats"]["payment_count"] == 2
        assert len(detail["contracts"]) == 1 and len(detail["contracts"][0]["payments"]) == 2
        assert len(detail["followups"]) >= 2

        # 报表与导出
        summary = data_of(client.get("/api/v1/crm/reports/summary", headers=admin))
        assert summary["customer_total"] == 2 and summary["lead_total"] == 1
        assert summary["contract_amount"] == 50000 and summary["received_amount"] == 20000
        assert summary["todos"]["counts"]["followups"] >= 1
        assert summary["todos"]["counts"]["payments"] >= 1
        assert summary["todos"]["counts"]["total"] >= 2
        for fmt in ("csv", "xlsx"):
            exp = client.get("/api/v1/crm/reports/export", params={"type": "contracts", "format": fmt}, headers=admin)
            assert exp.status_code == 200 and exp.content
            assert "attachment" in exp.headers.get("content-disposition", "")

        # 数据权限：sales 仅能看到自己的数据
        sales, _ = login(client, "sales_alice", sales_password)
        own_customers = data_of(client.get("/api/v1/crm/customers", headers=sales))
        own_ids = {item["id"] for item in own_customers["items"]}
        assert own_customers["total"] == 2 and customer["id"] in own_ids and converted_customer_id in own_ids
        other_customer = data_of(client.post("/api/v1/crm/customers", headers=admin, json={"name": "管理员客户"}))
        sales_customers = data_of(client.get("/api/v1/crm/customers", params={"keyword": "管理员客户"}, headers=sales))
        assert sales_customers["total"] == 0
        assert client.get(f"/api/v1/crm/customers/{other_customer['id']}/contacts", headers=sales).status_code == 403
        own_new = data_of(client.post("/api/v1/crm/leads", headers=sales, json={"name": "销售自己的线索", "owner_id": user["id"]}))
        assert own_new["owner_id"] == user["id"]

        # 字典与日志
        dict_item = data_of(client.post("/api/v1/admin/dicts", headers=admin, json={
            "category": "test_category", "label": "测试项", "value": "test_value",
        }))
        data_of(client.put(f"/api/v1/admin/dicts/{dict_item['id']}", headers=admin, json={"label": "测试项2"}))
        data_of(client.delete(f"/api/v1/admin/dicts/{dict_item['id']}", headers=admin))
        logs = data_of(client.get("/api/v1/admin/logs", headers=admin))
        assert logs["total"] >= 5

        # 删除与业务约束
        assert client.delete(f"/api/v1/crm/customers/{customer['id']}", headers=admin).status_code == 200
        assert client.delete(f"/api/v1/crm/customers/{customer['id']}", headers=admin).status_code == 404

    print("CRM_API_OK")


if __name__ == "__main__":
    main()
