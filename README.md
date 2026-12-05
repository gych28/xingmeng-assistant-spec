# 星梦智能助手 · XINGMENG Assistant

> AI 驱动的星座分析与周公解梦助手。填写出生信息生成个性化星座报告，描述梦境获得多角度解读；配套用户体系、历史记录与内容安全过滤。

<p align="left">
  <img alt="python" src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white">
  <img alt="fastapi" src="https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white">
  <img alt="mysql" src="https://img.shields.io/badge/MySQL-8.0+-4479A1?logo=mysql&logoColor=white">
  <img alt="license" src="https://img.shields.io/badge/License-MIT-green">
</p>

---

## 目录

- [功能特性](#功能特性)
- [技术栈](#技术栈)
- [系统架构](#系统架构)
- [目录结构](#目录结构)
- [快速开始](#快速开始)
- [环境变量](#环境变量)
- [接口一览](#接口一览)
- [测试](#测试)
- [部署](#部署)
- [安全与隐私](#安全与隐私)
- [开发约定](#开发约定)
- [License](#license)

---

## 功能特性

| 模块 | 说明 |
|---|---|
| 🔮 星座分析 | 7 个字段表单（含日期联动、功能点最多选 3 个），按出生日期推算太阳星座，AI 生成 5 大板块报告，SSE 伪流式逐字展示 |
| 🌙 周公解梦 | 8 个字段表单（10–500 字符、多选上限、18 岁确认），结合年龄/职业/状态生成 4 板块解读 |
| 👤 用户体系 | 注册（协议勾选留痕）/ 登录（用户名或邮箱）/ 退出；HttpOnly Cookie 会话，7 天有效，5 次错误锁定 5 分钟 |
| 📜 历史记录 | 列表分页（每页 10 条，按类型 Tab 筛选）、详情查看、删除单条、按类型清空，全部严格按 `user_id` 隔离 |
| 🛡️ 内容安全 | 违禁词 + 自伤倾向输入过滤；输出过滤不通过则整段丢弃、不落库、不展示 |
| ⏱️ 配额与限流 | 单用户 50 次/天（星座+解梦合计）、成功后 60 秒冷却、生成并发锁，均基于 MySQL 原子实现 |
| 🔐 数据加密 | 出生信息、梦境原文、AI 报告以 AES-256-GCM 加密落库 |

## 技术栈

- **前端**：原生 HTML + CSS + JavaScript（ES6），Hash 路由，无框架无构建
- **后端**：Python 3.11+ / FastAPI（异步）/ Pydantic v2 / SQLAlchemy 2.0 async
- **数据库**：MySQL 8.0+（InnoDB / utf8mb4）
- **AI**：DeepSeek API（OpenAI 兼容 `/chat/completions`）
- **依赖管理**：[uv](https://github.com/astral-sh/uv)（`pyproject.toml` + `uv.lock`）

## 系统架构

```
浏览器 (原生 JS / SSE)
        │  HttpOnly Cookie
        ▼
┌───────────────────────────┐
│  Nginx（生产静态托管+反代） │
└─────────────┬─────────────┘
              ▼
┌───────────────────────────┐        ┌──────────────┐
│  FastAPI (backend/app)    │ ─────► │  DeepSeek API │
│  api → services → repos    │        └──────────────┘
│  core(配置/安全/异常)      │
└─────────────┬─────────────┘
              ▼
        ┌──────────┐
        │  MySQL 8 │
        └──────────┘
```

分层规则：`api/` 只做参数接收与响应封装 → `services/` 承载业务规则 → `repositories/` 只做数据库读写（强制带 `user_id`）。

## 目录结构

```
.
├── backend/                 # 后端服务
│   ├── app/
│   │   ├── main.py          # FastAPI 入口、中间件、异常、路由注册
│   │   ├── core/            # config / security / deps / errors / database
│   │   ├── api/             # auth / analysis / history / health 路由
│   │   ├── models/          # SQLAlchemy ORM
│   │   ├── schemas/         # Pydantic 请求/响应
│   │   ├── services/        # 业务逻辑 + prompts + filters + quota
│   │   ├── repositories/    # 数据访问（带 user_id 过滤）
│   │   └── utils/           # crypto / zodiac / timeutil
│   ├── migrations/init.sql  # 建库建表脚本
│   ├── pyproject.toml
│   └── .env.example
├── frontend/                # 前端静态页面
│   ├── login.html / home.html / constellation.html / dream.html / history.html
│   ├── css/  js/
├── test/                    # pytest 集成测试
├── 需求文档/                 # PRD、用户故事、评审报告
├── 开发文档/                 # API 设计、数据库设计、任务拆解
├── 原型图/                   # 页面视觉原型
├── CLAUDE.md                # 工程约定（唯一事实来源索引）
├── docker-compose.yml       # 一键起 MySQL + 后端
└── README.md
```

## 快速开始

### 方式一：本地手动运行

```bash
# 1) 准备数据库（MySQL 8+）
mysql -u root -p < backend/migrations/init.sql

# 2) 配置环境变量
cd backend
cp .env.example .env        # 然后编辑 .env 填入真实值

# 3) 安装依赖并启动后端（默认 http://127.0.0.1:8000）
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 4) 另开终端，托管前端静态页（http://127.0.0.1:5173）
cd ../frontend
python -m http.server 5173
```

打开 `http://127.0.0.1:5173/login.html` 开始使用。

### 方式二：Docker Compose 一键起

```bash
cp backend/.env.example backend/.env   # 填入 DEEPSEEK_API_KEY 等
docker compose up --build              # 起 MySQL + 后端(8000)，自动建表
```

## 环境变量

全部变量见 [`backend/.env.example`](backend/.env.example)，关键项：

| 变量 | 说明 | 是否必填 |
|---|---|---|
| `DATABASE_URL` | MySQL 异步连接串（`mysql+aiomysql://...`） | ✅ |
| `DEEPSEEK_API_KEY` | DeepSeek 密钥，**禁止提交** | ✅ |
| `ENCRYPTION_KEY` | AES-256-GCM 主密钥，base64(32 字节) | ✅（生成：`python -c "import base64,os;print(base64.b64encode(os.urandom(32)).decode())"`） |
| `CORS_ORIGINS` | 逗号分隔，禁止 `*` | ✅ |
| `APP_ENV` | `dev` / `prod` | 建议 |
| `DAILY_LIMIT` / `COOLDOWN_SECONDS` | 每日次数 / 冷却秒数 | 可选 |

## 接口一览

基础路径 `/api/v1`，统一响应 `{ code, message, data }`；分析接口为 SSE（`text/event-stream`）。

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/auth/register` | 注册（含协议勾选） |
| POST | `/auth/login` | 登录（用户名或邮箱） |
| POST | `/auth/logout` | 退出登录 |
| GET | `/auth/me` | 当前用户（刷新恢复登录态） |
| POST | `/analysis/constellation` | 星座分析（SSE） |
| POST | `/analysis/dream` | 周公解梦（SSE） |
| GET | `/history` | 历史列表（type/page/pageSize） |
| GET | `/history/{id}` | 历史详情 |
| DELETE | `/history/{id}` | 删除单条 |
| DELETE | `/history` | 按类型清空 |
| GET | `/health` | 健康检查 |

字段细节以 [`开发文档/API设计.md`](开发文档/API设计.md) 为准。

## 测试

```bash
cd backend
uv run pytest -q            # 全部用例
uv run ruff check .         # 静态检查
```

- 测试直接复用 `star_dream` 库，只创建/清理 `pytest_` 前缀账号，不触碰真实数据。
- 测试环境 `DEEPSEEK_API_KEY` 置空，任何未 mock 的 AI 调用会快速失败——**CI 禁止真实调用 DeepSeek**。

## 部署

生产建议：Nginx 托管 `frontend/` 静态资源 + 反代 `/api/v1` 到后端；SSE 接口需关闭缓冲。

- 参考 [`deploy/nginx.conf`](deploy/nginx.conf)：`proxy_buffering off;`、`X-Accel-Buffering: no`。
- 容器化见 [`docker-compose.yml`](docker-compose.yml) 与 [`backend/Dockerfile`](backend/Dockerfile)。
- 生产环境必须：`APP_ENV=prod`（开启 Cookie `Secure`）、`CORS_ORIGINS` 精确匹配、密钥改由密钥管理服务提供。

## 安全与隐私

- ❌ **绝不提交** `.env`、API Key、数据库密码、加密密钥（已在 `.gitignore` 排除，CI 有泄漏扫描）。
- 敏感字段（出生信息/梦境/报告）AES-256-GCM 加密存储；密码 bcrypt 哈希。
- 所有查询强制带 `user_id`，越权访问不泄露记录存在性。
- 日志禁止记录出生信息、梦境原文、Prompt、模型原始输出。

## 开发约定

工程规范见 [`CLAUDE.md`](CLAUDE.md)（接口、数据库、前端、后端风格、安全红线等唯一事实来源）。

## License

[MIT](LICENSE) © 2025 gych28
