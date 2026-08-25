"""端到端集成测试：SSE 流式问答全链路（RAG 部分 monkeypatch，不依赖真实百炼 API）。"""
import json

import pytest

from app.services.rag.retrieval import RetrievedChunk

FAKE_CHUNKS = [
    RetrievedChunk(
        doc_id=1,
        chunk_idx=0,
        page=3,
        source="手机说明书.pdf",
        text="本手机整机保修期为一年，自购机之日起计算。" * 10,
        score=0.95,
    ),
    RetrievedChunk(
        doc_id=1,
        chunk_idx=1,
        page=5,
        source="手机说明书.pdf",
        text="电池属于易损耗件，保修期为六个月。" * 10,
        score=0.8,
    ),
]


@pytest.fixture
def fake_rag(monkeypatch):
    async def fake_retrieve(question, history=None):
        return FAKE_CHUNKS

    async def fake_astream_llm(messages):
        yield "根据资料[1]，本手机整机保修期为一年。"
        yield "另外[2]提到电池保修期为六个月。"

    monkeypatch.setattr("app.api.chat.retrieve", fake_retrieve)
    monkeypatch.setattr("app.api.chat.astream_llm", fake_astream_llm)


async def _register(client, username):
    resp = await client.post(
        "/api/auth/register", json={"username": username, "password": "abc12345"}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


async def _parse_sse(resp) -> list[tuple[str, dict]]:
    events = []
    buffer = ""
    async for chunk in resp.aiter_text():
        buffer += chunk
        while "\n\n" in buffer:
            block, buffer = buffer.split("\n\n", 1)
            event, data = "message", None
            for line in block.split("\n"):
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:"):
                    data = json.loads(line[5:].strip())
            if data is not None:
                events.append((event, data))
    return events


async def test_chat_stream_full_flow(client, fake_rag):
    token = await _register(client, "eve001")
    headers = {"Authorization": f"Bearer {token}"}

    async with client.stream(
        "POST",
        "/api/chat/stream",
        headers=headers,
        json={"conversation_id": None, "message": "这个手机保修期多久？"},
    ) as resp:
        assert resp.status_code == 200
        events = await _parse_sse(resp)

    kinds = [e for e, _ in events]
    assert kinds[0] == "meta"
    assert "delta" in kinds
    assert "citations" in kinds
    assert kinds[-1] == "done"

    meta = events[0][1]
    conversation_id = meta["conversation_id"]
    assistant_id = meta["assistant_message_id"]

    text = "".join(d["text"] for e, d in events if e == "delta")
    assert "保修期为一年" in text

    citations = next(d for e, d in events if e == "citations")
    assert [c["index"] for c in citations] == [1, 2]
    assert citations[0]["filename"] == "手机说明书.pdf"
    assert citations[0]["page"] == 3

    # 会话详情：消息与引用已持久化
    detail = await client.get(
        f"/api/conversations/{conversation_id}", headers=headers
    )
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert len(messages) == 2
    assistant = messages[1]
    assert assistant["id"] == assistant_id
    assert assistant["status"] == "done"
    assert len(assistant["citations"]) == 2

    # 会话列表含预览
    convs = await client.get("/api/conversations", headers=headers)
    assert convs.status_code == 200
    assert convs.json()[0]["id"] == conversation_id


async def test_chat_stream_empty_kb_no_hallucination(client, monkeypatch):
    async def fake_retrieve_empty(question, history=None):
        return []

    monkeypatch.setattr("app.api.chat.retrieve", fake_retrieve_empty)
    token = await _register(client, "frank01")
    headers = {"Authorization": f"Bearer {token}"}

    async with client.stream(
        "POST",
        "/api/chat/stream",
        headers=headers,
        json={"conversation_id": None, "message": "随便问问"},
    ) as resp:
        events = await _parse_sse(resp)

    text = "".join(d["text"] for e, d in events if e == "delta")
    assert "知识库中未找到相关内容" in text
    citations = next(d for e, d in events if e == "citations")
    assert citations == []


async def test_conversation_isolation(client):
    token_a = await _register(client, "grace01")
    token_b = await _register(client, "henry01")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    created = await client.post("/api/conversations", headers=headers_a, json={})
    conv_id = created.json()["id"]

    # 用户 B 无法访问 A 的会话（404 而非 403，不泄露存在性）
    assert (
        await client.get(f"/api/conversations/{conv_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.delete(f"/api/conversations/{conv_id}", headers=headers_b)
    ).status_code == 404

    # A 正常访问与删除
    assert (
        await client.get(f"/api/conversations/{conv_id}", headers=headers_a)
    ).status_code == 200
    assert (
        await client.delete(f"/api/conversations/{conv_id}", headers=headers_a)
    ).status_code == 204


async def test_upload_rejects_non_pdf(client):
    login = await client.post(
        "/api/auth/login", json={"username": "admin", "password": "123456"}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.post(
        "/api/admin/documents",
        headers=headers,
        files={"file": ("evil.exe", b"MZ\x90\x00fake", "application/octet-stream")},
    )
    assert resp.status_code == 400
