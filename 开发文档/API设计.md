# API 设计文档

| 项目 | 内容 |
|---|---|
| 文档版本 | v1.1 |
| 状态 | 待技术评审 |
| 基础路径 | `/api/v1` |
| 协议 | HTTPS；普通接口 `application/json`；分析接口 `text/event-stream` |
| 鉴权 | HttpOnly Cookie 会话，有效期 7 天 |
| 关联文档 | `开发文档/数据库设计.md`、`开发文档/开发任务拆解.md`、各 PRD 与需求说明、根目录 `CLAUDE.md` |

> 本文是实现口径，覆盖全部对外接口。与早期接口草案的差异见第十节。
>
> v1.1 变更：新增 `DELETE /history/{id}` 与 `DELETE /history`，接口总数 9 → 11。

---

## 一、接口总览

共 11 个接口，全部以 `/api/v1` 为前缀。

| # | 方法 | 路径 | 名称 | 鉴权 | 说明 | 需求来源 |
|---|---|---|---|---|---|---|
| 1 | POST | `/auth/register` | 注册 | 否 | 用户名/密码/邮箱/协议 | 用户注册需求说明 |
| 2 | POST | `/auth/login` | 登录 | 否 | 用户名或邮箱登录 | 用户登录需求说明 |
| 3 | POST | `/auth/logout` | 退出登录 | 是 | 服务端删除会话 | 用户登录需求说明 8 |
| 4 | GET | `/auth/me` | 当前用户 | 是 | 登录态恢复 | 主页面/前端登录守卫（补充） |
| 5 | POST | `/analysis/constellation` | 星座分析 | 是 | SSE 流式 | PRD-星座分析 |
| 6 | POST | `/analysis/dream` | 周公解梦 | 是 | SSE 流式 | PRD-周公解梦 |
| 7 | GET | `/history` | 历史列表 | 是 | 分页 + Tab 筛选 | 历史记录查看需求说明 |
| 8 | GET | `/history/{id}` | 历史详情 | 是 | 只读 | 历史记录查看需求说明 |
| 9 | DELETE | `/history/{id}` | 删除单条 | 是 | 仅删除本人记录 | 补充接口（前端删除按钮） |
| 10 | DELETE | `/history` | 清空记录 | 是 | 按 Tab 清空本人记录 | 补充接口（前端清空按钮） |
| 11 | GET | `/health` | 健康检查 | 否 | 运维探活 | 补充接口 |

> 4、9、10 与 11 不在原需求文档中：4 与 11 服务于登录态恢复和运维探活，9 与 10 服务于前端已实现的删除/清空按钮，均标记为**补充接口**。

---

## 二、通用约定

### 2.1 请求

- 除注册、登录、健康检查外，全部接口要求有效会话 Cookie；缺失/无效返回 `401 / 40101`，过期返回 `401 / 40102`。
- 写接口（POST）校验 `Origin` 或 CSRF Token，拒绝跨站请求。
- 请求体字段名统一 `camelCase`；后端 Pydantic 模型按此命名（`alias` 方式）。
- 文本字段默认去除首尾空格；密码、梦境内容不去除内部空格与换行。

### 2.2 响应包裹

成功与业务失败统一返回：

```json
{ "code": 0, "message": "ok", "data": {} }
```

- `code = 0` 成功；非 0 为业务错误码，**同时设置对应 HTTP 状态码**，禁止返回 HTTP 200 表示失败。
- SSE 接口不走包裹，见第五节。
- 错误响应中禁止出现堆栈、SQL、上游原始响应。

### 2.3 参数校验失败格式

```json
{
  "code": 40001,
  "message": "参数校验失败",
  "data": { "fields": { "dream": "梦境内容至少 10 个字符" } }
}
```

- `data.fields`：字段名 → 提示文案；多字段同时出错全部返回，前端在对应字段下同时展示。
- 文案直接取自需求文档，不自行改写。

### 2.4 字符计数

统一按 **Unicode 码点**：Python `len(text)`，JS `Array.from(text).length`。前端 `maxlength` 仅作软限制，服务端必须复核。

### 2.5 时间格式

对外统一 `YYYY-MM-DD HH:mm`（UTC+8，精确到分钟），前端不做时区转换。请求中的日期为 `YYYY-MM-DD`，时间为 `HH:mm`。

### 2.6 错误码

| HTTP | code | 含义 | 前端处理 |
|---|---|---|---|
| 400 | 40001 | 参数校验失败 | 按 `data.fields` 展示 |
| 400 | 40002 | 内容包含不适宜信息 | 提示"内容包含不适宜信息，请修改后重试" |
| 401 | 40101 | 未登录或凭证无效 | 跳转登录页 |
| 401 | 40102 | 凭证已过期 | 跳转登录页 |
| 401 | **40103** | 用户名或密码错误 | 表单下方统一提示 |
| 404 | 40401 | 记录不存在或无权查看 | 提示并返回列表 |
| 409 | 40901 | 用户名已存在 | 用户名下方提示 |
| 409 | 40902 | 邮箱已被注册 | 邮箱下方提示 |
| 422 | 42201 | 命中自伤倾向 | 展示 `data.helpText`，不进入生成 |
| 423 | 42301 | 账号已锁定 | 提示"账号已锁定，请 5 分钟后重试" |
| 429 | 42901 | 重复提交 / 60 秒冷却中 | 提示"请勿重复提交，请稍候" |
| 429 | 42902 | 今日次数已达上限 | 提示"今日次数已达上限" |
| 500 | 50001 | AI 生成失败或超时 | 提示"生成失败，请重试" |
| 500 | 50002 | 输出内容过滤未通过 | 同上，不展示任何已接收内容 |
| 503 | 50301 | 全站限流 | 提示"当前使用人数较多，请稍后再试" |

> `40103` 为登录接口专用错误码，前端在登录页原地提示，不跳转。

---

## 三、认证接口

### 3.1 注册 `POST /auth/register`

请求体：

| 字段 | 类型 | 必填 | 规则 |
|---|---|---|---|
| `username` | string | 是 | 3–20 个字符，仅字母/数字/下划线；自动去首尾空格 |
| `password` | string | 是 | 6–20 个字符，仅字母和数字，必须同时含字母和数字，不允许空格 |
| `confirmPassword` | string | 是 | 与 `password` 完全一致 |
| `email` | string | 是 | 标准邮箱格式，≤254 个字符；自动转小写 |
| `agreed` | boolean | 是 | 必须为 `true`（勾选《用户协议》《隐私政策》） |

```json
{
  "username": "xm_user01",
  "password": "abc123",
  "confirmPassword": "abc123",
  "email": "user@example.com",
  "agreed": true
}
```

成功 `200`：

```json
{ "code": 0, "message": "ok", "data": { "userId": 1 } }
```

- 注册成功**不自动登录**，前端跳登录页并回填用户名。

失败：

| 场景 | HTTP / code |
|---|---|
| 字段为空或格式不合规 | 400 / 40001（`data.fields`） |
| 两次密码不一致 | 400 / 40001 → `confirmPassword` |
| 未勾选协议 | 400 / 40001 → `agreed`：「请阅读并同意用户协议与隐私政策」 |
| 用户名已存在 | 409 / 40901「用户名已存在」 |
| 邮箱已被注册 | 409 / 40902「邮箱已被注册」 |

服务端写入：`users`（`password_hash` 用 bcrypt/argon2id，`agreed_at` 当前时间，`policy_version` 当前协议版本）。

---

### 3.2 登录 `POST /auth/login`

请求体：

| 字段 | 类型 | 必填 | 规则 |
|---|---|---|---|
| `account` | string | 是 | 含 `@` 按邮箱匹配（小写），否则按用户名匹配（不区分大小写）；自动去首尾空格 |
| `password` | string | 是 | 区分大小写，不去除首尾空格 |

```json
{ "account": "user@example.com", "password": "abc123" }
```

成功 `200`（会话通过 `Set-Cookie` 下发，响应体不返回 token）：

```json
{ "code": 0, "message": "ok", "data": { "userId": 1, "expiresIn": 604800 } }
```

响应头：

```
Set-Cookie: sid=<opaque>; HttpOnly; SameSite=Lax; Path=/; Max-Age=604800
```

失败：

| 场景 | HTTP / code | message |
|---|---|---|
| 字段为空 | 400 / 40001 | 请输入用户名或邮箱 / 请输入密码 |
| 账号不存在或密码错误 | 401 / 40103 | 用户名或密码错误（不区分两种情况） |
| 账号锁定 | 423 / 42301 | 账号已锁定，请 5 分钟后重试 |

服务端行为：

- 成功：清零 `failed_login_count`、`locked_until`；新增 `sessions` 行（只存 token 的 SHA-256）。
- 失败：`failed_login_count + 1`；达到 5 次写入 `locked_until = now + 5 分钟`。
- 账号不存在**不计入失败次数**，且不透露是否存在。

---

### 3.3 退出登录 `POST /auth/logout`

- 请求体：无。
- 鉴权：是；但**即使会话已失效也返回 200**（幂等）。

成功 `200`：

```json
{ "code": 0, "message": "ok", "data": {} }
```

服务端行为：删除当前会话行，响应头 `Set-Cookie: sid=; Max-Age=0`。

---

### 3.4 当前用户 `GET /auth/me`（补充）

- 用途：页面刷新后恢复登录态；前端登录守卫使用。

成功 `200`：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "userId": 1,
    "username": "xm_user01",
    "createdAt": "2026-11-01 09:30"
  }
}
```

- 不返回邮箱（主页不展示用户信息，减少暴露面）。
- 未登录返回 `401 / 40101`，前端据此跳登录页。

---

## 四、分析接口

### 4.1 通用要求（两个分析接口共用）

鉴权与拦截顺序（必须按此顺序，命中即返回，不调用模型、不落库）：

```
1. 会话鉴权            → 40101 / 40102
2. 参数校验            → 40001
3. 输入敏感内容判定    → 40002（违禁）/ 42201（自伤）
4. 并发锁              → 42901（生成中或 60 秒冷却内，同类型）
5. 每日次数预检        → 42902
6. 调用 AI（超时 60s） → 50001
7. 输出内容过滤        → 50002
8. 落库 → SSE 推送
```

- 第 1–5 步失败返回 **JSON 错误**（标准包裹），**不建立 SSE 流**。
- 第 6–7 步失败已进入流，以 `event: error` 下发。
- 每日 50 次为**星座 + 解梦合计**，只计成功；失败可直接重试。
- 60 秒冷却按「用户 + 类型」判定：同类型成功 60 秒内再次提交返回 `42901`；不同类型互不影响。

### 4.2 星座分析 `POST /analysis/constellation`

请求体：

| 字段 | 类型 | 必填 | 规则 |
|---|---|---|---|
| `birthDate` | string | 是 | `YYYY-MM-DD`，年份 1991–2008 |
| `birthTime` | string | 是* | `HH:mm`；`birthTimeUnknown=true` 时必须为空字符串 |
| `birthTimeUnknown` | boolean | 是 | 是否"出生时间不确定" |
| `birthPlace` | string | 是 | 1–20 个字符 |
| `gender` | string | 是 | `male` / `female` |
| `relationship` | string | 是 | `single`（单身）/ `in_relationship`（恋爱）/ `married`（已婚） |
| `occupation` | string | 是 | 1–20 个字符 |
| `focus` | string[] | 是 | `personality` / `career` / `emotion` / `wealth` / `health` / `other`，至少 1 个，除 `other` 外最多 3 个 |
| `focusOther` | string | 否 | 含 `other` 时必填，≤20 个字符 |

```json
{
  "birthDate": "1998-10-01",
  "birthTime": "14:30",
  "birthTimeUnknown": false,
  "birthPlace": "杭州",
  "gender": "female",
  "relationship": "single",
  "occupation": "设计师",
  "focus": ["career", "emotion", "other"],
  "focusOther": "学业"
}
```

服务端处理：

- 按出生日期推算太阳星座（边界见 PRD 第六章），**前端不重复实现**。
- 输出 5 个板块：`## 星座类型`、`## 性格特点`、`## 近期运势`、`## 幸运色 / 幸运数字`、`## 建议和提醒`。
- 摘要：`星座 · 关注点`，如 `天秤座 · 事业/情感`。

### 4.3 周公解梦 `POST /analysis/dream`

请求体：

| 字段 | 类型 | 必填 | 规则 |
|---|---|---|---|
| `dream` | string | 是 | 10–500 个字符（含标点） |
| `dreamTime` | string | 是 | `last_night` / `days_2_3` / `within_week` / `long_ago` / `other` |
| `dreamTimeOther` | string | 否 | `dreamTime=other` 时必填，≤10 个字符 |
| `gender` | string | 是 | `male` / `female` |
| `ageRange` | string | 是 | `18-25` / `26-35` / `36-45` / `46-55` / `56+` |
| `occupation` | string | 是 | 1–20 个字符 |
| `recentState` | string[] | 是 | `stressed` / `happy` / `anxious` / `tired` / `calm` / `other`，至少 1 个，除 `other` 外最多 2 个 |
| `recentStateOther` | string | 否 | 含 `other` 时必填，≤20 个字符 |
| `focus` | string[] | 是 | `career` / `emotion` / `health` / `other`，至少 1 个，除 `other` 外最多 2 个 |
| `focusOther` | string | 否 | 含 `other` 时必填，≤20 个字符 |
| `adultConfirmed` | boolean | 是 | 必须为 `true`，否则 40001：「请确认已满 18 周岁」 |

```json
{
  "dream": "梦见自己在一条很长的走廊里跑，找不到出口……",
  "dreamTime": "last_night",
  "dreamTimeOther": "",
  "gender": "male",
  "ageRange": "26-35",
  "occupation": "程序员",
  "recentState": ["stressed", "other"],
  "recentStateOther": "连续加班",
  "focus": ["career"],
  "focusOther": "",
  "adultConfirmed": true
}
```

服务端处理：

- 输出 4 个板块：`## 梦境核心寓意`、`## 不同角度解读`、`## 现实生活建议`、`## 整体评价`。
- 摘要：梦境内容前 30 个字符，超出截断加省略号。

### 4.4 SSE 响应格式（4.2 / 4.3 相同）

响应头：

```
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-store
Connection: keep-alive
X-Accel-Buffering: no
```

事件：

```
event: chunk
data: {"text":"## 星座类型\n你是天秤座（9/23-10/23）..."}

event: chunk
data: {"text":"\n\n## 性格特点\n..."}

event: done
data: {"recordId": 123}

event: error
data: {"code": 50002, "message": "生成失败，请重试"}
```

规则：

1. **先过滤后推送**：服务端接收完整输出 → 内容过滤通过 → 落库 → 才开始发第一个 `chunk`。
2. 过滤未通过：只发 `error`，不发送任何正文，不落库。
3. 生成期间每 15 秒发送心跳注释 `:\n\n`。
4. 客户端断开：服务端感知后停止推送，**不落库、不续传**。
5. 展示速率由前端控制（100 字/秒，≤10 秒）；服务端分块按字符切分，不能切断 Markdown 标题。
6. `done` 的 `recordId` 与 `analysis_records.id` 一致。

---

## 五、历史接口

### 5.1 列表 `GET /history`

查询参数：

| 参数 | 类型 | 默认 | 规则 |
|---|---|---|---|
| `type` | string | `all` | `all` / `constellation` / `dream` |
| `page` | int | 1 | ≥1，非法值按 1 |
| `pageSize` | int | 10 | 固定 10，传入其他值忽略 |

请求示例：`GET /api/v1/history?type=dream&page=2`

成功 `200`：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "total": 23,
    "page": 2,
    "pageSize": 10,
    "items": [
      {
        "id": 123,
        "type": "dream",
        "typeLabel": "周公解梦",
        "summary": "梦见自己在一条很长的走廊里跑，找不到出口…",
        "createdAt": "2026-11-19 17:20"
      }
    ]
  }
}
```

规则：

- 只查当前 `user_id`；按 `created_at DESC, id DESC` 排序。
- 切换 Tab 后从第 1 页开始（前端行为）。
- `summary` 由服务端解密 `summary_cipher` 后返回。
- 条数超出总数时返回空 `items`，`total` 仍为真实总数。

### 5.2 详情 `GET /history/{id}`

- `id`：记录 ID（`BIGINT UNSIGNED`）。

成功 `200`：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "id": 123,
    "type": "constellation",
    "typeLabel": "星座分析",
    "summary": "天秤座 · 事业/情感",
    "createdAt": "2026-11-19 17:20",
    "resultText": "## 星座类型\n你是天秤座（9/23-10/23）……"
  }
}
```

失败：

| 场景 | HTTP / code | message |
|---|---|---|
| `id` 非数字 | 400 / 40001 | 参数校验失败 |
| 记录不存在或不属于当前用户 | 404 / 40401 | 记录不存在或无权查看 |

规则：

- SQL 条件必须同时含 `id` 与 `user_id`，禁止先查出再比对。
- 不存在与无权查看返回**完全相同**的响应，不泄露记录是否存在。

### 5.3 删除 `DELETE /history/{id}`

- 需要登录态，并通过 `Origin` 校验。

成功 `200`：

```json
{ "code": 0, "message": "ok", "data": { "deleted": 1 } }
```

失败：

| 场景 | HTTP / code | message |
|---|---|---|
| 记录不存在或不属于当前用户 | 404 / 40401 | 记录不存在或无权查看 |
| `id` 非数字 | 400 / 40001 | 参数校验失败 |
| `Origin` 不合法 | 403 / 40001 | 请求来源不合法 |

规则：删除条件必须同时含 `id` 与 `user_id`。

### 5.4 清空 `DELETE /history`

查询参数：

| 参数 | 类型 | 默认 | 规则 |
|---|---|---|---|
| `type` | string | `all` | `all` / `constellation` / `dream`，非法值返回 40001 |

成功 `200`：

```json
{ "code": 0, "message": "ok", "data": { "deleted": 12 } }
```

规则：

- 只删除当前 `user_id` 的记录；`type=all` 清空该用户全部记录，其余按类型清空。
- `deleted` 为实际删除条数，无记录时返回 `0`。

---

## 六、运维接口

### 6.1 健康检查 `GET /health`

- 无鉴权；仅检查进程存活与数据库连通。

成功 `200`：

```json
{ "code": 0, "message": "ok", "data": { "status": "ok", "db": "ok" } }
```

异常 `503`：`{ "code": 50001, "message": "service unavailable", "data": { "status": "degraded", "db": "error" } }`

---

## 七、接口与数据表对照

| 接口 | 读表 | 写表 |
|---|---|---|
| `POST /auth/register` | `users` | `users` |
| `POST /auth/login` | `users` | `sessions`、`users`（计数/锁定） |
| `POST /auth/logout` | `sessions` | `sessions`（删除） |
| `GET /auth/me` | `sessions`、`users` | — |
| `POST /analysis/constellation` | `daily_usage`、`generation_state` | `analysis_records`、`daily_usage`、`generation_state` |
| `POST /analysis/dream` | 同上 | 同上 |
| `GET /history` | `analysis_records` | — |
| `GET /history/{id}` | `analysis_records` | — |
| `DELETE /history/{id}` | `analysis_records` | `analysis_records`（删除） |
| `DELETE /history` | `analysis_records` | `analysis_records`（删除） |
| 全部分析失败路径 | — | `filter_hits`（仅命中过滤时） |

---

## 八、枚举对照

| 场景 | 接口值 | 中文 |
|---|---|---|
| 记录类型 | `constellation` / `dream` | 星座分析 / 周公解梦 |
| 性别 | `male` / `female` | 男 / 女 |
| 情感状态 | `single` / `in_relationship` / `married` | 单身 / 恋爱 / 已婚 |
| 星座关注点 | `personality` / `career` / `emotion` / `wealth` / `health` / `other` | 性格 / 事业 / 情感 / 财运 / 健康 / 其他 |
| 做梦时间 | `last_night` / `days_2_3` / `within_week` / `long_ago` / `other` | 昨晚 / 2-3 天前 / 一周内 / 更久以前 / 其他 |
| 年龄段 | `18-25` / `26-35` / `36-45` / `46-55` / `56+` | 同上 |
| 近期状态 | `stressed` / `happy` / `anxious` / `tired` / `calm` / `other` | 压力大 / 开心 / 焦虑 / 疲惫 / 平静 / 其他 |
| 解梦关注点 | `career` / `emotion` / `health` / `other` | 事业 / 感情 / 健康 / 其他 |

规则：含 `other` 时对应 `xxxOther` 必填；「其他」不占名额上限。

---

## 九、完整调用时序

### 9.1 登录 + 分析

```
前端 → POST /auth/login
     ← 200 + Set-Cookie

前端 → POST /analysis/constellation (Cookie)
     ← 200 text/event-stream
        event: chunk ...
        event: done {"recordId":123}

前端 → GET /history?type=all&page=1 (Cookie)
     ← 200 { total, items }
```

### 9.2 失败分支

| 阶段 | 表现 |
|---|---|
| 未登录 | 401 JSON，前端跳登录 |
| 参数错误 | 400 JSON + `data.fields` |
| 违禁词 | 400 JSON（40002） |
| 自伤倾向 | 422 JSON（42201）+ `helpText` |
| 生成中/冷却 | 429 JSON（42901） |
| 次数用尽 | 429 JSON（42902） |
| AI 超时/异常 | SSE `event: error`（50001），无正文 |
| 输出过滤未通过 | SSE `event: error`（50002），无正文 |

---

## 十、与需求文档草案的差异（需确认后回写）

| # | 项 | 原草案 | 本文方案 | 原因 |
|---|---|---|---|---|
| 1 | 登录失败错误码 | 仅写"返回 401" | 新增 `40103` | 40101/40102 前端语义是"跳登录页"，登录页自身不能再跳 |
| 2 | 登录成功响应 | 返回 `sessionToken` | 仅 Set-Cookie，不返回 token | 避免 XSS 读取凭证；与 CLAUDE.md 12.2 一致 |
| 3 | 获取当前用户 | 无 | 新增 `GET /auth/me` | 刷新页面恢复登录态 |
| 4 | 健康检查 | 无 | 新增 `GET /health` | 运维探活 |
| 5 | 分析失败的响应形态 | 未区分 | 明确：拦截阶段返回 JSON，生成阶段返回 SSE error | 避免前端两种解析混用 |
| 6 | `ageRange` 取值 | `26-35` 等 | 补 `56+` | PRD 有"56 及以上"档 |

---

## 十一、已确认事项

原「待确认事项」已于 2026-11-19 定稿，后续实现以本节为准。

| # | 事项 | 结论 |
|---|---|---|
| 1 | 鉴权方案 | **Cookie**。`HttpOnly; SameSite=Lax; Path=/`，生产追加 `Secure`；响应体不返回 token，前端一律 `credentials: "include"` |
| 2 | CSRF 防护 | **只做 `Origin` 校验**，与 `CORS_ORIGINS` 精确匹配，不匹配直接拒绝；不引入 CSRF Token |
| 3 | 今日剩余次数 | **不提供** `GET /quota`，由 `42902` 被动提示 |
| 4 | 请求幂等 | **不做**客户端 `requestId`，依靠 60 秒冷却防重 |
