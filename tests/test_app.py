# -*- coding: utf-8 -*-
"""核心工具函数与 API 接口回归测试。"""

import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as app_module


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """将历史记录与知识库重定向到临时目录，避免污染真实数据。"""
    monkeypatch.setattr(app_module, "HISTORY_DB", str(tmp_path / "history.db"))
    monkeypatch.setattr(app_module, "RAG_DB", str(tmp_path / "knowledge.db"))
    return tmp_path


@pytest.fixture
def client(isolated_db):
    with TestClient(app_module.app) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def test_extract_json_plain():
    assert app_module.extract_json('{"小红书": "文案"}') == {"小红书": "文案"}


def test_extract_json_fenced():
    raw = '```json\n{"抖音": "口播稿"}\n```'
    assert app_module.extract_json(raw) == {"抖音": "口播稿"}


def test_extract_json_embedded():
    raw = '结果如下：{"B站": "硬核解读"} 希望满意。'
    assert app_module.extract_json(raw) == {"B站": "硬核解读"}


@pytest.mark.parametrize("bad", ["", "not json", '{"a":'])
def test_extract_json_invalid(bad):
    with pytest.raises(ValueError):
        app_module.extract_json(bad)


def test_chunk_text_empty():
    assert app_module.chunk_text("") == []


def test_chunk_text_single_chunk():
    assert app_module.chunk_text("abc", chunk_size=10, overlap=2) == ["abc"]


def test_chunk_text_with_overlap():
    assert app_module.chunk_text("abcdefghij", chunk_size=4, overlap=2) == [
        "abcd", "cdef", "efgh", "ghij",
    ]


def test_cosine_similarity_identical():
    assert app_module.cosine_similarity([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)


def test_cosine_similarity_orthogonal():
    assert app_module.cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)


def test_cosine_similarity_zero_vector():
    assert app_module.cosine_similarity([0, 0], [1, 1]) == 0.0


@pytest.mark.parametrize("intent,data,expected", [
    ("1", {"search_query": "GPT-5"}, "GPT-5"),
    ("1", {}, "AI 最新资讯 新闻"),
    ("3", {"title": "Transformer"}, "Transformer"),
    ("2", {}, ""),
])
def test_build_search_query(intent, data, expected):
    assert app_module.build_search_query(intent, data) == expected


def test_build_user_prompt_intent4():
    out = app_module.build_user_prompt("4", {"app": "某App", "competitors": "A B"})
    assert "某App" in out
    assert "A B" in out


# ---------------------------------------------------------------------------
# 请求校验与 Prompt 组装
# ---------------------------------------------------------------------------

def test_prepare_generation_rejects_invalid_intent(isolated_db):
    req = app_module.GenerateRequest(api_key="k", intent="9", data={})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(app_module.prepare_generation(req))
    assert exc.value.status_code == 400


def test_prepare_generation_rejects_empty_api_key(isolated_db):
    req = app_module.GenerateRequest(api_key="  ", intent="2", data={})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(app_module.prepare_generation(req))
    assert exc.value.status_code == 400


def test_prepare_generation_intent1_requires_content_or_search(isolated_db):
    req = app_module.GenerateRequest(api_key="k", intent="1", data={"title": "某新闻"})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(app_module.prepare_generation(req))
    assert "请粘贴资讯内容" in exc.value.detail


def test_prepare_generation_valid_returns_prompts(isolated_db):
    req = app_module.GenerateRequest(
        api_key="k",
        intent="2",
        data={"name": "某工具"},
        platforms=["小红书"],
        length_desc="约100字",
    )
    platforms, system_prompt, user_prompt = asyncio.run(app_module.prepare_generation(req))
    assert platforms == ["小红书"]
    assert "小红书" in system_prompt
    assert "约100字" in system_prompt
    assert "某工具" in user_prompt


def test_prepare_generation_search_failure_degrades(isolated_db, monkeypatch):
    async def boom(*args, **kwargs):
        raise RuntimeError("tavily down")

    monkeypatch.setattr(app_module, "search_tavily", boom)
    req = app_module.GenerateRequest(
        api_key="k",
        intent="1",
        data={"title": "某新闻", "content": "新闻正文"},
        search_key="tvly-test",
    )
    platforms, _system_prompt, user_prompt = asyncio.run(app_module.prepare_generation(req))
    assert len(platforms) == 4
    assert "新闻正文" in user_prompt


def test_retrieve_empty_when_no_chunks(isolated_db):
    assert asyncio.run(app_module.retrieve("k", "查询")) == ""


# ---------------------------------------------------------------------------
# API 接口
# ---------------------------------------------------------------------------

def test_generate_endpoint(client, monkeypatch):
    async def fake_llm(*args, **kwargs):
        return {"小红书": "测试文案"}

    monkeypatch.setattr(app_module, "call_llm", fake_llm)
    resp = client.post(
        "/api/generate",
        json={
            "api_key": "k",
            "intent": "2",
            "data": {"name": "某工具"},
            "platforms": ["小红书"],
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["platforms"] == ["小红书"]
    assert body["result"]["小红书"] == "测试文案"


def test_history_endpoint_records_generation(client, monkeypatch):
    async def fake_llm(*args, **kwargs):
        return {"小红书": "测试文案"}

    monkeypatch.setattr(app_module, "call_llm", fake_llm)
    client.post(
        "/api/generate",
        json={
            "api_key": "k",
            "intent": "2",
            "data": {"name": "某工具"},
            "platforms": ["小红书"],
        },
    )
    items = client.get("/api/history?limit=5").json()["items"]
    assert len(items) == 1
    assert items[0]["intent"] == "2"
    assert items[0]["result"]["小红书"] == "测试文案"


def test_generate_stream_endpoint(client, monkeypatch):
    async def fake_stream(*args, **kwargs):
        yield '{"小红书": "'
        yield '测试文案"}'

    monkeypatch.setattr(app_module, "call_llm_stream", fake_stream)
    resp = client.post(
        "/api/generate/stream",
        json={
            "api_key": "k",
            "intent": "2",
            "data": {"name": "某工具"},
            "platforms": ["小红书"],
        },
    )
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    assert "data:" in resp.text
    assert "[DONE]" in resp.text


def test_refine_endpoint(client, monkeypatch):
    async def fake_llm(*args, **kwargs):
        return {"小红书": "修改后文案"}

    monkeypatch.setattr(app_module, "call_llm", fake_llm)
    resp = client.post(
        "/api/generate/refine",
        json={
            "api_key": "k",
            "previous_result": "{}",
            "feedback": "更口语一点",
            "platforms": ["小红书"],
        },
    )
    assert resp.status_code == 200
    assert resp.json()["result"]["小红书"] == "修改后文案"


def test_rag_upload_status_clear(client, monkeypatch):
    async def fake_embedding(api_key, text):
        return [1.0, 0.0]

    monkeypatch.setattr(app_module, "get_embedding", fake_embedding)
    resp = client.post(
        "/api/rag/upload",
        json={"api_key": "k", "text": "abcdefghij", "name": "文档A"},
    )
    assert resp.status_code == 200
    assert resp.json()["chunks"] == 1
    assert resp.json()["documents"] == 1

    status = client.get("/api/rag/status").json()
    assert status["count"] == 1
    assert status["documents"] == 1

    assert client.post("/api/rag/clear").json()["count"] == 0


def test_rag_supports_multiple_documents(client, monkeypatch):
    async def fake_embedding(api_key, text):
        return [1.0, 0.0]

    monkeypatch.setattr(app_module, "get_embedding", fake_embedding)
    client.post("/api/rag/upload", json={"api_key": "k", "text": "abcdefghij", "name": "A"})
    client.post("/api/rag/upload", json={"api_key": "k", "text": "klmnopqrst", "name": "B"})
    status = client.get("/api/rag/status").json()
    assert status["documents"] == 2
    assert status["count"] == 2


# ---------------------------------------------------------------------------
# Agent 编排
# ---------------------------------------------------------------------------

GOOD_COPY = (
    "这是一段足够长的测试文案，我觉得这个工具真的挺实用，平时写东西能省不少时间，"
    "你也可以试试看，感觉还挺顺手的。"
)


def test_agent_run_endpoint(client, monkeypatch):
    calls = {"n": 0}

    async def fake_llm(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return {
                "intent": "2",
                "search_query": "",
                "platforms": ["小红书"],
                "data": {"name": "某工具", "info": "一个测试工具"},
            }
        return {"小红书": GOOD_COPY}

    monkeypatch.setattr(app_module, "call_llm", fake_llm)
    resp = client.post(
        "/api/agent/run",
        json={"api_key": "k", "goal": "给某工具写小红书推广文案", "max_revisions": 0},
    )
    assert resp.status_code == 200
    body = resp.json()
    names = [s["step"] for s in body["steps"]]
    assert names[:4] == ["plan", "tools", "generate", "critic"]
    assert body["result"]["小红书"] == GOOD_COPY
    assert "average" in body["evaluation"]


def test_agent_revises_low_score(client, monkeypatch):
    responses = [
        {
            "intent": "2",
            "search_query": "",
            "platforms": ["小红书"],
            "data": {"name": "某工具", "info": "一个测试工具"},
        },
        {"小红书": "好"},
        {"小红书": GOOD_COPY},
    ]
    idx = {"i": 0}

    async def fake_llm(*args, **kwargs):
        item = responses[min(idx["i"], len(responses) - 1)]
        idx["i"] += 1
        return item

    monkeypatch.setattr(app_module, "call_llm", fake_llm)
    resp = client.post(
        "/api/agent/run",
        json={"api_key": "k", "goal": "写推广文案", "max_revisions": 1},
    )
    assert resp.status_code == 200
    body = resp.json()
    names = [s["step"] for s in body["steps"]]
    assert "revise" in names
    assert body["revisions"] == 1
    assert body["evaluation"]["average"] >= 4.0


def test_agent_planner_fallback(client, monkeypatch):
    calls = {"n": 0}

    async def fake_llm(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("planner down")
        return {"小红书": GOOD_COPY}

    monkeypatch.setattr(app_module, "call_llm", fake_llm)
    resp = client.post(
        "/api/agent/run",
        json={"api_key": "k", "goal": "写推广文案", "platforms": ["小红书"], "max_revisions": 0},
    )
    assert resp.status_code == 200
    steps = resp.json()["steps"]
    assert steps[0]["step"] == "plan"
    assert steps[0]["status"] == "fallback"
    assert steps[0]["detail"]["reason"] == "planner down"


def test_agent_rejects_empty_goal(client):
    resp = client.post("/api/agent/run", json={"api_key": "k", "goal": "  "})
    assert resp.status_code == 400
