"""security 纯逻辑单元测试：bcrypt 密码哈希与 JWT 签发/解析（不依赖网络与数据库）。"""
import base64
import json
from datetime import datetime, timedelta, timezone

import jwt

from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)


def _b64decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _b64encode_json(obj: dict) -> str:
    raw = json.dumps(obj, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class TestPasswordHash:
    def test_哈希后的密码不等于原文且可校验通过(self):
        hashed = hash_password("abc12345")
        assert hashed != "abc12345"
        assert verify_password("abc12345", hashed) is True

    def test_错误密码校验失败(self):
        hashed = hash_password("abc12345")
        assert verify_password("wrong-password", hashed) is False

    def test_相同密码两次哈希结果不同_盐值随机(self):
        assert hash_password("abc12345") != hash_password("abc12345")

    def test_非法哈希值校验返回False而非抛异常(self):
        assert verify_password("abc12345", "") is False
        assert verify_password("abc12345", "not-a-bcrypt-hash") is False


class TestJWT:
    def test_签发后能解析出用户与角色(self):
        token = create_access_token(7, is_admin=True)
        payload = decode_token(token)
        assert payload is not None
        assert payload["sub"] == "7"
        assert payload["role"] == "admin"

    def test_普通用户角色为user(self):
        payload = decode_token(create_access_token(3, is_admin=False))
        assert payload["role"] == "user"

    def test_过期token解析失败(self):
        expired = jwt.encode(
            {
                "sub": "1",
                "role": "user",
                "iat": datetime.now(timezone.utc),
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            "test-secret",
            algorithm="HS256",
        )
        assert decode_token(expired) is None

    def test_篡改payload的token解析失败(self):
        # 把 role 改成 admin 但保留原签名 → 签名校验必须失败
        token = create_access_token(1, is_admin=False)
        header_b64, payload_b64, signature = token.split(".")
        tampered = json.loads(_b64decode(payload_b64))
        tampered["role"] = "admin"
        forged = f"{header_b64}.{_b64encode_json(tampered)}.{signature}"
        assert decode_token(forged) is None

    def test_错误密钥签名的token解析失败(self):
        forged = jwt.encode(
            {"sub": "1", "role": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
            "attacker-secret",
            algorithm="HS256",
        )
        assert decode_token(forged) is None

    def test_垃圾输入解析失败(self):
        assert decode_token("not-a-token") is None
        assert decode_token("") is None
        assert decode_token("a.b.c") is None
