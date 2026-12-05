"""健康检查测试。"""


async def test_health_ok(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "code": 0,
        "message": "ok",
        "data": {"status": "ok", "db": "ok"},
    }
