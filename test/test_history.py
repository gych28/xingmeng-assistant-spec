"""历史记录接口测试：列表、详情、删除、清空与数据隔离。"""

from datetime import datetime, timedelta

from conftest import API, register_user
from sqlalchemy import select

from app.core.database import session_factory
from app.core.timeutil import fmt_minute, now_utc8
from app.models.analysis import AnalysisRecord
from app.utils.crypto import encrypt_text


async def login_user(client) -> int:
    response, username, _, password = await register_user(client)
    assert response.status_code == 200
    user_id = response.json()["data"]["userId"]
    login = await client.post(
        f"{API}/auth/login",
        json={"account": username, "password": password},
    )
    assert login.status_code == 200
    return user_id


async def register_only(client) -> int:
    """只注册不登录，用于构造其他用户的数据。"""
    response, _, _, _ = await register_user(client)
    assert response.status_code == 200
    return response.json()["data"]["userId"]


async def add_record(
    user_id: int,
    *,
    record_type: str = "constellation",
    summary: str = "天秤座 · 性格/情感",
    result: str = "## 星座类型\n你是天秤座（9/23-10/23）。",
    created_at: datetime | None = None,
) -> int:
    async with session_factory() as db:
        record = AnalysisRecord(
            user_id=user_id,
            type=record_type,
            input_cipher=encrypt_text("{}"),
            summary_cipher=encrypt_text(summary),
            result_cipher=encrypt_text(result),
            created_at=created_at or now_utc8(),
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return record.id


async def record_exists(record_id: int) -> bool:
    async with session_factory() as db:
        result = await db.execute(select(AnalysisRecord.id).where(AnalysisRecord.id == record_id))
        return result.scalar_one_or_none() is not None


async def test_list_requires_login(client) -> None:
    response = await client.get(f"{API}/history")

    assert response.status_code == 401
    assert response.json()["code"] == 40101


async def test_list_only_own_records_in_desc_order(client) -> None:
    user_id = await login_user(client)
    other_id = await register_only(client)
    now = now_utc8()

    first = await add_record(
        user_id,
        summary="天秤座 · 性格",
        created_at=now - timedelta(minutes=2),
    )
    second = await add_record(
        user_id,
        record_type="dream",
        summary="梦见在走廊里跑",
        created_at=now - timedelta(minutes=1),
    )
    third = await add_record(user_id, summary="天秤座 · 事业", created_at=now)
    await add_record(other_id, summary="他人的记录")

    response = await client.get(f"{API}/history?type=all&page=1")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["total"] == 3
    assert data["page"] == 1
    assert data["pageSize"] == 10
    assert [item["id"] for item in data["items"]] == [third, second, first]
    assert [item["typeLabel"] for item in data["items"]] == [
        "星座分析",
        "周公解梦",
        "星座分析",
    ]
    assert data["items"][0]["summary"] == "天秤座 · 事业"
    assert data["items"][2]["createdAt"] == fmt_minute(now - timedelta(minutes=2))


async def test_type_filter(client) -> None:
    user_id = await login_user(client)
    await add_record(user_id, summary="星座摘要")
    dream_id = await add_record(user_id, record_type="dream", summary="解梦摘要")

    response = await client.get(f"{API}/history?type=dream&page=1")

    data = response.json()["data"]
    assert data["total"] == 1
    assert [item["id"] for item in data["items"]] == [dream_id]
    assert data["items"][0]["typeLabel"] == "周公解梦"


async def test_pagination_and_page_size_ignored(client) -> None:
    user_id = await login_user(client)
    now = now_utc8()
    ids = [await add_record(user_id, created_at=now - timedelta(minutes=i)) for i in range(12)]

    response = await client.get(f"{API}/history?type=all&page=2&pageSize=5")

    data = response.json()["data"]
    assert data["total"] == 12
    assert data["page"] == 2
    assert data["pageSize"] == 10
    assert [item["id"] for item in data["items"]] == [ids[10], ids[11]]

    zero_page = (await client.get(f"{API}/history?type=all&page=0")).json()["data"]
    assert zero_page["page"] == 1
    assert len(zero_page["items"]) == 10

    beyond = (await client.get(f"{API}/history?type=all&page=99")).json()["data"]
    assert beyond["items"] == []
    assert beyond["total"] == 12


async def test_invalid_type_returns_param_error(client) -> None:
    await login_user(client)

    response = await client.get(f"{API}/history?type=foo")

    assert response.status_code == 400
    assert response.json()["code"] == 40001
    assert response.json()["data"]["fields"]["type"] == "参数格式不正确"


async def test_detail_returns_decrypted_content(client) -> None:
    user_id = await login_user(client)
    record_id = await add_record(
        user_id,
        summary="天秤座 · 情感",
        result="## 星座类型\n你是天秤座（9/23-10/23）。",
    )

    response = await client.get(f"{API}/history/{record_id}")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == record_id
    assert data["type"] == "constellation"
    assert data["typeLabel"] == "星座分析"
    assert data["summary"] == "天秤座 · 情感"
    assert data["resultText"] == "## 星座类型\n你是天秤座（9/23-10/23）。"


async def test_detail_hides_existence_for_other_user(client) -> None:
    await login_user(client)
    other_id = await register_only(client)
    other_record = await add_record(other_id, summary="他人的记录")

    own_response = await client.get(f"{API}/history/{other_record}")
    missing_response = await client.get(f"{API}/history/999999999")

    for response in (own_response, missing_response):
        assert response.status_code == 404
        assert response.json() == {
            "code": 40401,
            "message": "记录不存在或无权查看",
            "data": {},
        }


async def test_detail_non_numeric_id_returns_param_error(client) -> None:
    await login_user(client)

    response = await client.get(f"{API}/history/abc")

    assert response.status_code == 400
    assert response.json()["code"] == 40001


async def test_delete_own_record_only(client) -> None:
    user_id = await login_user(client)
    own_record = await add_record(user_id)
    other_id = await register_only(client)
    other_record = await add_record(other_id, summary="他人的记录")

    response = await client.delete(f"{API}/history/{own_record}")

    assert response.status_code == 200
    assert response.json()["code"] == 0
    assert response.json()["data"]["deleted"] == 1
    assert not await record_exists(own_record)

    denied = await client.delete(f"{API}/history/{other_record}")
    assert denied.status_code == 404
    assert denied.json()["code"] == 40401
    assert await record_exists(other_record)


async def test_clear_by_type_only_own_records(client) -> None:
    user_id = await login_user(client)
    await add_record(user_id, summary="星座一")
    await add_record(user_id, summary="星座二")
    dream_id = await add_record(user_id, record_type="dream", summary="解梦")
    other_id = await register_only(client)
    other_record = await add_record(other_id, summary="他人的星座")

    response = await client.delete(f"{API}/history?type=constellation")

    assert response.status_code == 200
    assert response.json()["data"]["deleted"] == 2
    assert await record_exists(dream_id)
    assert await record_exists(other_record)

    clear_all = await client.delete(f"{API}/history?type=all")
    assert clear_all.json()["data"]["deleted"] == 1
    assert not await record_exists(dream_id)


async def test_clear_invalid_type_returns_param_error(client) -> None:
    await login_user(client)

    response = await client.delete(f"{API}/history?type=foo")

    assert response.status_code == 400
    assert response.json()["code"] == 40001


async def test_delete_rejects_foreign_origin(client) -> None:
    user_id = await login_user(client)
    record_id = await add_record(user_id)

    response = await client.delete(
        f"{API}/history/{record_id}",
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40001
    assert await record_exists(record_id)
