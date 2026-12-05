"""星座分析接口测试：成功、失败、配额、锁与数据落库。"""

import json
from datetime import timedelta

from conftest import API, register_user
from sqlalchemy import select

from app.core.database import session_factory
from app.core.timeutil import now_utc8
from app.models.analysis import AnalysisRecord, DailyUsage, FilterHit, GenerationState
from app.services import ai_client
from app.services.analysis import iter_chunks
from app.utils.crypto import decrypt_text

VALID = {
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

REPORT = """## 星座类型
你是天秤座（9/23-10/23），平衡与审美的象征。
## 性格特点
你在做选择时会反复权衡，也会照顾身边人的感受。
## 近期运势
事业上适合先梳理优先级；感情上适合坦诚沟通；健康上注意规律作息。
## 幸运色 / 幸运数字
幸运色是雾蓝色，幸运数字是 6，它们能帮你在纷乱中保持从容。
## 建议和提醒
先完成最重要的一件事；给重要的人留出专心相处的时间；睡前放下手机。"""


async def auth_login(client) -> tuple[int, str]:
    response, username, _, password = await register_user(client)
    assert response.status_code == 200
    user_id = response.json()["data"]["userId"]
    login = await client.post(
        f"{API}/auth/login",
        json={"account": username, "password": password},
    )
    assert login.status_code == 200
    return user_id, username


async def post_constellation(client, payload: dict | None = None):
    return await client.post(
        f"{API}/analysis/constellation",
        json=payload or VALID,
    )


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


async def load_record(record_id: int, user_id: int) -> AnalysisRecord:
    async with session_factory() as db:
        result = await db.execute(
            select(AnalysisRecord).where(
                AnalysisRecord.id == record_id,
                AnalysisRecord.user_id == user_id,
            )
        )
        record = result.scalar_one_or_none()
        assert record is not None
        return record


async def load_usage(user_id: int) -> int:
    async with session_factory() as db:
        result = await db.execute(
            select(DailyUsage.used_count).where(
                DailyUsage.user_id == user_id,
                DailyUsage.usage_date == now_utc8().date(),
            )
        )
        return int(result.scalar_one_or_none() or 0)


async def load_state(user_id: int) -> GenerationState | None:
    async with session_factory() as db:
        result = await db.execute(
            select(GenerationState).where(
                GenerationState.user_id == user_id,
                GenerationState.type == "constellation",
            )
        )
        return result.scalar_one_or_none()


async def count_filter_hits(user_id: int) -> int:
    async with session_factory() as db:
        result = await db.execute(select(FilterHit).where(FilterHit.user_id == user_id))
        return len(result.scalars().all())


async def test_malformed_json_returns_body_field(client) -> None:
    response = await client.post(
        f"{API}/analysis/constellation",
        content=b"{bad}",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001
    assert response.json()["data"]["fields"]["body"] == "参数格式不正确"


async def test_requires_login(client) -> None:
    response = await post_constellation(client)

    assert response.status_code == 401
    assert response.json()["code"] == 40101
    assert response.headers["content-type"].startswith("application/json")


async def test_success_streams_saves_and_increments_usage(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)
    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    response = await post_constellation(client)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert events[0][0] == "chunk"
    assert events[-1][0] == "done"
    assert "".join(data["text"] for name, data in events if name == "chunk") == REPORT
    record_id = events[-1][1]["recordId"]

    record = await load_record(record_id, user_id)
    assert decrypt_text(record.summary_cipher) == "天秤座 · 事业/情感"
    assert decrypt_text(record.result_cipher) == REPORT
    saved_input = json.loads(decrypt_text(record.input_cipher))
    assert saved_input["birthDate"] == "1998-10-01"
    assert saved_input["birthTime"] == "14:30"
    assert saved_input["focus"] == ["career", "emotion"]

    assert await load_usage(user_id) == 1
    state = await load_state(user_id)
    assert state is not None
    assert state.locked_until is None
    assert state.last_success_at is not None
    assert len(calls) == 1

    # 成功后 60 秒内同类型再次提交被拒绝
    second = await post_constellation(client)
    assert second.status_code == 429
    assert second.json()["code"] == 42901
    assert len(calls) == 1


async def test_ai_failure_returns_error_and_saves_nothing(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)

    async def fail_generate(system_prompt: str, user_prompt: str) -> str:
        raise ai_client.AIError("boom")

    monkeypatch.setattr(ai_client, "generate", fail_generate)

    response = await post_constellation(client)

    assert response.status_code == 200
    events = parse_sse(response.text)
    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == 50001

    async with session_factory() as db:
        records = (
            (await db.execute(select(AnalysisRecord).where(AnalysisRecord.user_id == user_id)))
            .scalars()
            .all()
        )
    assert records == []
    assert await load_usage(user_id) == 0
    state = await load_state(user_id)
    assert state is not None and state.locked_until is None


async def test_output_filter_blocks_and_saves_nothing(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)

    async def forbidden_generate(system_prompt: str, user_prompt: str) -> str:
        return REPORT + "\n这里出现了赌博内容"

    monkeypatch.setattr(ai_client, "generate", forbidden_generate)

    response = await post_constellation(client)

    events = parse_sse(response.text)
    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == 50002

    async with session_factory() as db:
        records = (
            (await db.execute(select(AnalysisRecord).where(AnalysisRecord.user_id == user_id)))
            .scalars()
            .all()
        )
    assert records == []
    assert await load_usage(user_id) == 0
    assert await count_filter_hits(user_id) == 1

    async with session_factory() as db:
        hit = (await db.execute(select(FilterHit).where(FilterHit.user_id == user_id))).scalar_one()
    assert hit.hit_type == "output"
    assert hit.scene == "constellation"


async def test_input_forbidden_returns_json(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)
    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)
    payload = dict(VALID, occupation="赌博")

    response = await post_constellation(client, payload)

    assert response.status_code == 400
    assert response.json()["code"] == 40002
    assert response.json()["message"] == "内容包含不适宜信息，请修改后重试"
    assert calls == []
    assert await count_filter_hits(user_id) == 1
    assert await load_usage(user_id) == 0


async def test_input_self_harm_returns_help_text(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)
    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)
    payload = dict(VALID, occupation="自杀")

    response = await post_constellation(client, payload)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == 42201
    assert body["data"]["helpText"]
    assert "心理" in body["data"]["helpText"]
    assert calls == []
    assert await count_filter_hits(user_id) == 1

    async with session_factory() as db:
        hit = (await db.execute(select(FilterHit).where(FilterHit.user_id == user_id))).scalar_one()
    assert hit.hit_type == "self_harm"


async def test_daily_limit(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)
    now = now_utc8()
    async with session_factory() as db:
        db.add(
            DailyUsage(
                user_id=user_id,
                usage_date=now.date(),
                used_count=50,
                created_at=now,
                updated_at=now,
            )
        )
        await db.commit()

    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    response = await post_constellation(client)

    assert response.status_code == 429
    assert response.json()["code"] == 42902
    assert response.json()["message"] == "今日次数已达上限"
    assert calls == []
    state = await load_state(user_id)
    assert state is not None and state.locked_until is None


async def test_cooldown_rejects_without_calling_ai(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)
    now = now_utc8()
    async with session_factory() as db:
        db.add(
            GenerationState(
                user_id=user_id,
                type="constellation",
                locked_until=None,
                last_success_at=now,
                updated_at=now,
            )
        )
        await db.commit()

    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    response = await post_constellation(client)

    assert response.status_code == 429
    assert response.json()["code"] == 42901
    assert calls == []


async def test_concurrent_lock_rejects(client, monkeypatch) -> None:
    user_id, _ = await auth_login(client)
    now = now_utc8()
    async with session_factory() as db:
        db.add(
            GenerationState(
                user_id=user_id,
                type="constellation",
                locked_until=now + timedelta(minutes=1),
                last_success_at=None,
                updated_at=now,
            )
        )
        await db.commit()

    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    response = await post_constellation(client)

    assert response.status_code == 429
    assert response.json()["code"] == 42901
    assert calls == []


async def test_validation_error_returns_fields(client, monkeypatch) -> None:
    await auth_login(client)
    calls: list[tuple[str, str]] = []

    async def fake_generate(system_prompt: str, user_prompt: str) -> str:
        calls.append((system_prompt, user_prompt))
        return REPORT

    monkeypatch.setattr(ai_client, "generate", fake_generate)

    response = await post_constellation(client, dict(VALID, birthDate="1990-01-01"))
    assert response.status_code == 400
    assert response.json()["code"] == 40001
    assert response.json()["data"]["fields"]["birthDate"] == "出生日期需在 1991-2008 年之间"

    response = await post_constellation(
        client, dict(VALID, focus=["personality", "career", "emotion", "wealth"])
    )
    assert response.json()["data"]["fields"]["focus"] == "最多选择 3 个关注点"
    assert calls == []


def test_chunks_do_not_split_headings() -> None:
    chunks = iter_chunks(REPORT, 40)
    assert "".join(chunks) == REPORT
    assert all(len(chunk) <= 40 for chunk in chunks)
    for heading in (
        "## 星座类型",
        "## 性格特点",
        "## 近期运势",
        "## 幸运色 / 幸运数字",
        "## 建议和提醒",
    ):
        assert any(heading in chunk for chunk in chunks)
