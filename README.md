# 中小微企业客户关系管理系统（CRM 一期）

面向中小微企业销售与客户管理场景的 CRM Web 系统，覆盖线索、客户、联系人、销售跟进、商机、合同与回款台账、统计报表及系统管理。

当前状态：**一期功能开发/联调版本**（项目资料模板见 `docs/QES_CRM客户管理系统/`）。

## 技术栈

- 后端：Python 3.9+、FastAPI、SQLAlchemy 2、Pydantic 2
- 数据库：开发环境 SQLite，生产环境 PostgreSQL
- 前端：Vue 3 + TypeScript + Vite
- 认证：JWT 风格访问令牌、PBKDF2 密码哈希、RBAC 角色权限
- 报表导出：CSV / XLSX（openpyxl）

## 目录结构

```
crm/
├── backend/
│   ├── app/
│   │   ├── core/        # 配置、数据库、认证、权限、错误处理
│   │   ├── routers/     # auth、crm、reports、system 接口
│   │   ├── models.py    # 数据实体
│   │   ├── schemas.py   # 请求模型
│   │   ├── services.py  # 序列化、编号、日志等公共逻辑
│   │   ├── seed.py      # 角色、管理员、字典与演示数据
│   │   └── main.py      # 应用入口
│   ├── tests/           # 后端接口测试
│   └── requirements.txt
├── frontend/
│   ├── src/views/       # 工作台、线索、客户、跟进、商机、合同回款、报表、系统管理
│   ├── src/api.ts       # API 客户端
│   ├── src/styles.css   # 管理后台样式
│   └── vite.config.ts
└── docs/QES_CRM客户管理系统/   # 项目资料模板（部分信息待人工填写）
```

## 本地启动

### 1. 后端

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8001
```

- 默认数据库：`backend/data/crm.db`（首次启动自动建表并写入字典和演示数据）
- 接口文档：http://127.0.0.1:8001/docs
- 健康检查：http://127.0.0.1:8001/health

可用环境变量覆盖配置：

| 环境变量 | 说明 |
| --- | --- |
| `DATABASE_URL` | 数据库连接串，默认 `sqlite:///backend/data/crm.db` |
| `DATA_DIR` | 数据目录 |
| `JWT_SECRET` | 访问令牌签名密钥（生产环境必须修改） |
| `SEED_ADMIN_USERNAME` / `SEED_ADMIN_PASSWORD` | 初始管理员账号密码 |
| `SEED_DEMO_DATA` | 是否写入演示数据，默认 `true`，设为 `false` 可关闭 |

### 2. 前端

```bash
cd frontend
npm install
npm run dev
```

- 访问地址：http://127.0.0.1:5181
- 开发环境已配置 `/api` 代理到 `http://127.0.0.1:8001`
- 生产构建：`npm run build`（脚本自动优先使用 Node 18）

### 开发环境默认账号

| 账号 | 密码 | 角色 | 数据范围 |
| --- | --- | --- | --- |
| `admin` | `Admin@123456` | 系统管理员 | 全部数据 |
| `manager` | `Admin@123456` | 销售主管 | 全部数据 |
| `sales` | `Admin@123456` | 销售人员 | 本人数据 |

> 以上账号仅用于本地开发联调，部署前请通过环境变量修改管理员密码，并按需清理演示账号。

## 主要功能

- **工作台**：客户、线索、商机、合同、回款 KPI，待办提醒（待跟进、到期回款、临近成交商机）及最近跟进/回款记录
- **线索管理**：线索登记、编辑、负责人分配、线索转客户、删除
- **客户管理**：客户档案、行业/规模/分级标签、查重提示、负责人转移、联系人维护、客户 360 全景详情（联系人/跟进时间线/商机/合同回款）
- **销售跟进**：按客户/线索/商机关联跟进记录、下次跟进时间
- **商机管理**：商机登记、列表与销售看板视图切换、拖拽推进阶段、预计金额与成交日期、赢单/输单
- **合同与回款**：合同台账、回款计划、回款登记、逾期状态、合同回款汇总
- **统计报表**：经营汇总看板，客户/线索/商机/合同/回款 CSV、XLSX 导出
- **系统管理**：用户管理、角色权限、数据字典、操作日志
- **数据权限**：管理员/主管可看全部数据，销售人员仅看本人负责的数据，写操作和导出受权限控制

## 后端接口概览

统一前缀 `/api/v1`，成功响应结构为 `{"code": "OK", "message": "success", "data": ...}`。

- 认证：`POST /auth/login`、`GET /auth/me`、`POST /auth/logout`
- CRM：`/crm/leads`、`/crm/customers`、`/crm/customers/{id}/contacts`、`/crm/follow-ups`、`/crm/opportunities`、`/crm/contracts`、`/crm/payments`
- 报表：`GET /crm/reports/summary`、`GET /crm/reports/export?type=...&format=csv|xlsx`
- 系统管理：`/admin/users`、`/admin/roles`、`/admin/permissions`、`/admin/dicts`、`/admin/logs`
- 元数据：`GET /crm/meta`（负责人、字典、状态枚举）

## 测试

```bash
cd backend
.venv/bin/python tests/test_crm_api.py
```

测试使用独立临时 SQLite 数据库，不会污染 `backend/data/crm.db`。

## 项目资料

`docs/QES_CRM客户管理系统/` 中包含项目资料模板：

- `01 业务合同（CRM客户管理系统）.docx`
- `02 项目计划书.docx`
- `03 需求说明书.docx`
- `04 项目系统方案.docx`

文档中保留 `【待填写】` 的商务、人员与日期信息需人工补齐后再归档。
