# 贡献指南 · Contributing

感谢参与「星梦智能助手」。动手前请先读 [`CLAUDE.md`](CLAUDE.md)（工程约定，唯一事实来源索引）。

## 开发环境

```bash
# 后端
cd backend
cp .env.example .env      # 填入 DATABASE_URL / DEEPSEEK_API_KEY / ENCRYPTION_KEY
uv sync
uv run uvicorn app.main:app --reload --port 8000

# 前端（另开终端）
cd frontend
python -m http.server 5173
```

## 提交前自查

- [ ] `cd backend && uv run ruff check .` 通过
- [ ] `cd backend && uv run pytest -q` 通过
- [ ] 未提交 `.env`、密钥、日志、虚拟环境
- [ ] 接口/表结构变更已同步 `开发文档/`

## 分支与提交

- 分支：`feat/xxx`、`fix/xxx`、`docs/xxx`
- 提交信息遵循约定式提交：`feat: ...`、`fix: ...`、`docs: ...`、`refactor: ...`、`test: ...`

## 代码红线（摘自 CLAUDE.md）

- 所有数据库查询必须带 `user_id` 过滤；禁止接受前端传入的 `user_id`。
- 禁止在日志/错误中输出出生信息、梦境原文、Prompt、模型原始输出。
- 禁止明文存储敏感字段；密码 bcrypt、业务数据 AES-256-GCM。
- 禁止绕过内容过滤直接展示或落库 AI 输出。
- 前端不引入框架、不改原型主题、不把会话写入 localStorage。

## Pull Request

1. 从 `main` 切出功能分支。
2. 保证 CI 通过（secret-scan + ruff + pytest）。
3. PR 描述说明改动点、影响范围、测试方式。
