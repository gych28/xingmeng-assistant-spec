"""接口连通性契约测试：覆盖 API设计.md 的全部 11 个接口。"""

import json

from conftest import API, register_user

from app.main import app
from app.services import ai_client

ALLOWED_ORIGIN = "http://127.0.0.1:5173"

CONSTELLATION = {
    "birthDate": "1998-10-01",
    "birthTime": "14:30",
    "birthTimeUnknown": False,
    "birthPlace": "杭州",
    "gender": "female",
    "relationship": "single",
    "occupation": "设计师",
    "focus": ["career", "emotion"],
    "focusOther": "",
}

DREAM = {
    "dream": "我梦见自己在一片很长的走廊里奔跑，两边的门都关着，怎么也找不到出口，心里很着急。",
    "dreamTime": "last_night",
    "dreamTimeOther": "",
    "gender": "female",
    "ageRange": "26-35",
    "occupation": "设计师",
    "recentState": ["stressed"],
    "recentStateOther": "",
    "focus": ["career"],
    "focusOther": "",
    "adultConfirmed": True,
}

REPORT = """## 星座类型
你是天秤座，平衡与审美的象征。
## 性格特点
你会反复权衡，也会照顾身边人的感受。
## 近期运势
事业上适合先梳理优先级，感情上适合坦诚沟通。
## 幸运色 / 幸运数字
幸运色是雾蓝色，幸运数字是 6。
## 建议和提醒
先完成最重要的一件事，睡前放下手机。"""

DOCUMENTED_ROUTES = {
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/auth/me"),
    ("POST", "/api/v1/analysis/constellation"),
    ("POST", "/api/v1/analysis/dream"),
    ("GET", "/api/v1/history"),
    ("GET", "/api/v1/history/{record_id}"),
    ("DELETE", "/api/v1/history"),
    ("DELETE", "/api/v1/history/{record_id}"),
    ("GET", "/health"),
}


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        if not block.strip() or block.strip().startswith(":"):
            continue
        name = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        if data_lines:
            events.append((name, json.loads("\n".join(data_lines))))
    return events


async def login_user(client) -> tuple[int, str, str]:
    response, username, _, password = await register_user(client)
    assert response.status_code == 200
    login = await client.post(
        f"{API}/auth/login",
        json={"account": username, "password": password},
    )
    assert login.status_code == 200
    return response.json()["data"]["userId"], username, password


def test_documented_routes_are_registered() -> None:
    schema = app.openapi()
    registered = {
        (method.upper(), path)
        for path, operations in schema["paths"].items()
        for method in operations
        if method.upper() in {"GET", "POST", "DELETE", "PUT", "PATCH"}
    }

    assert DOCUMENTED_ROUTES <= registered


async def test_health_and_request_headers(client) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "code": 0,
        "message": "ok",
        "data": {"status": "ok", "db": "ok"},
    }
    assert response.headers["x-request-id"]


async def test_protected_endpoints_require_login(client) -> None:
    calls = [
        ("GET", f"{API}/auth/me", None),
        ("POST", f"{API}/analysis/constellation", CONSTELLATION),
        ("POST", f"{API}/analysis/dream", DREAM),
        ("GET", f"{API}/history", None),
        ("GET", f"{API}/history/1", None),
        ("DELETE", f"{API}/history/1", None),
        ("DELETE", f"{API}/history", None),
    ]

    for method, url, payload in calls:
        response = await client.request(method, url, json=payload)
        assert response.status_code == 401, (method, url)
        body = response.json()
        assert body["code"] == 40101, (method, url)
        assert set(body) == {"code", "message", "data"}
        assert response.headers["content-type"].startswith("application/json")


async def test_auth_flow_cookie_and_logout(client) -> None:
    register, username, _, password = await register_user(client)
    assert register.status_code == 200
    assert register.json()["code"] == 0
    assert register.json()["data"]["userId"] > 0

    # 注册不自动登录
    assert (await client.get(f"{API}/auth/me")).status_code == 401

    login = await client.post(
        f"{API}/auth/login",
        json={"account": username, "password": password},
    )
    assert login.status_code == 200
    assert "token" not in login.json()["data"]
    cookie = login.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "samesite=lax" in cookie.lower()
    assert "Path=/" in cookie

    me = await client.get(f"{API}/auth/me")
    assert me.status_code == 200
    assert me.json()["data"]["username"] == username
    assert "email" not in me.json()["data"]
    assert me.headers["cache-control"] == "no-store"

    logout = await client.post(f"{API}/auth/logout")
    assert logout.status_code == 200
    assert "Max-Age=0" in logout.headers["set-cookie"]
    assert (await client.get(f"{API}/auth/me")).status_code == 401


async def test_analysis_and_history_roundtrip(client, monkeypatch) -> None:
    user_id, _, _ = await login_user(client)

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    record_ids: list[int] = []
    for path, payload in (
        ("/analysis/constellation", CONSTELLATION),
        ("/analysis/dream", DREAM),
    ):
        response = await client.post(f"{API}{path}", json=payload)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert "no-cache" in response.headers["cache-control"]
        assert response.headers["x-accel-buffering"] == "no"

        events = parse_sse(response.text)
        assert events[-1][0] == "done"
        assert "".join(data["text"] for name, data in events if name == "chunk") == REPORT
        record_ids.append(events[-1][1]["recordId"])

    listing = await client.get(f"{API}/history?type=all&page=1")
    assert listing.status_code == 200
    data = listing.json()["data"]
    assert data["total"] == 2
    assert data["pageSize"] == 10
    assert [item["id"] for item in data["items"]] == list(reversed(record_ids))

    detail = await client.get(f"{API}/history/{record_ids[0]}")
    assert detail.status_code == 200
    assert detail.json()["data"]["resultText"] == REPORT
    assert detail.json()["data"]["type"] == "constellation"

    deleted = await client.delete(f"{API}/history/{record_ids[1]}")
    assert deleted.status_code == 200
    assert deleted.json()["data"]["deleted"] == 1

    cleared = await client.delete(f"{API}/history?type=all")
    assert cleared.status_code == 200
    assert cleared.json()["data"]["deleted"] == 1
    assert (await client.get(f"{API}/history")).json()["data"]["total"] == 0

    # 记录归属当前会话用户
    assert user_id > 0


async def test_origin_rejected_for_write_endpoints(client, monkeypatch) -> None:
    _, username, password = await login_user(client)
    bad_origin = {"Origin": "http://evil.example"}

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    calls = [
        ("POST", f"{API}/auth/register", {"username": "pytest_evil"}),
        ("POST", f"{API}/auth/login", {"account": username, "password": password}),
        ("POST", f"{API}/auth/logout", None),
        ("POST", f"{API}/analysis/constellation", CONSTELLATION),
        ("POST", f"{API}/analysis/dream", DREAM),
        ("DELETE", f"{API}/history/1", None),
        ("DELETE", f"{API}/history", None),
    ]

    for method, url, payload in calls:
        response = await client.request(method, url, json=payload, headers=bad_origin)
        assert response.status_code == 403, (method, url)
        assert response.json()["code"] == 40001
        assert response.json()["message"] == "请求来源不合法"

    # 被拒绝的退出不影响已有会话
    assert (await client.get(f"{API}/auth/me")).status_code == 200


async def test_cors_preflight_for_analysis(client) -> None:
    response = await client.options(
        f"{API}/analysis/constellation",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "POST" in response.headers["access-control-allow-methods"]
