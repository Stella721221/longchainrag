"""认证与权限测试（不依赖真实模型 API）。"""
import pytest


async def test_register_login_and_me(client):
    resp = await client.post(
        "/api/auth/register", json={"username": "alice01", "password": "abc12345"}
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["username"] == "alice01"
    assert data["user"]["is_admin"] is False

    token = data["access_token"]
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alice01"

    # 重新登录
    login = await client.post(
        "/api/auth/login", json={"username": "alice01", "password": "abc12345"}
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


async def test_admin_seeded(client):
    resp = await client.post(
        "/api/auth/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["user"]["is_admin"] is True
    assert data["user"]["username"] == "admin"


async def test_register_reserved_admin_name(client):
    resp = await client.post(
        "/api/auth/register", json={"username": "admin", "password": "abc12345"}
    )
    assert resp.status_code == 400


async def test_register_weak_password(client):
    # "short1" 只有 6 位，被 Pydantic 以 422 拦截；其余被端点校验以 400 拦截
    for pw, expected in [("short1", (400, 422)), ("12345678", (400,)), ("abcdefgh", (400,))]:
        resp = await client.post(
            "/api/auth/register", json={"username": "weakpw", "password": pw}
        )
        assert resp.status_code in expected, f"{pw} 应被拒绝"


async def test_register_duplicate_username(client):
    await client.post(
        "/api/auth/register", json={"username": "bob001", "password": "abc12345"}
    )
    resp = await client.post(
        "/api/auth/register", json={"username": "bob001", "password": "abc12345"}
    )
    assert resp.status_code == 400


async def test_wrong_password(client):
    resp = await client.post(
        "/api/auth/login", json={"username": "admin", "password": "wrong-password"}
    )
    assert resp.status_code == 401


async def test_change_password(client):
    reg = await client.post(
        "/api/auth/register", json={"username": "carol01", "password": "abc12345"}
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 旧密码错误
    resp = await client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"old_password": "wrong-old", "new_password": "xyz98765"},
    )
    assert resp.status_code == 400

    # 正常修改
    resp = await client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"old_password": "abc12345", "new_password": "xyz98765"},
    )
    assert resp.status_code == 200

    # 新密码可登录
    login = await client.post(
        "/api/auth/login", json={"username": "carol01", "password": "xyz98765"}
    )
    assert login.status_code == 200


async def test_unauthenticated_rejected(client):
    assert (await client.get("/api/auth/me")).status_code == 401
    assert (await client.get("/api/conversations")).status_code == 401
    assert (await client.get("/api/admin/documents")).status_code == 401


async def test_normal_user_cannot_access_admin_api(client):
    reg = await client.post(
        "/api/auth/register", json={"username": "dave01", "password": "abc12345"}
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/api/admin/documents", headers=headers)).status_code == 403
    assert (await client.get("/api/admin/stats", headers=headers)).status_code == 403


async def test_invalid_token(client):
    resp = await client.get(
        "/api/auth/me", headers={"Authorization": "Bearer invalid-token"}
    )
    assert resp.status_code == 401
