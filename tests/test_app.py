# -*- coding: utf-8 -*-
"""核心工具函数与 API 接口回归测试。"""

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as app_module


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


# ---------------------------------------------------------------------------
# 请求校验与 Prompt 组装
# ---------------------------------------------------------------------------

def test_prepare_generation_rejects_invalid_intent():
    req = app_module.GenerateRequest(api_key="k", intent="9", data={})
    with pytest.raises(HTTPException) as exc:
        app_module.prepare_generation(req)
    assert exc.value.status_code == 400


def test_prepare_generation_rejects_empty_api_key():
    req = app_module.GenerateRequest(api_key="  ", intent="2", data={})
    with pytest.raises(HTTPException) as exc:
        app_module.prepare_generation(req)
    assert exc.value.status_code == 400


def test_prepare_generation_intent1_requires_content_or_search():
    req = app_module.GenerateRequest(api_key="k", intent="1", data={"title": "某新闻"})
    with pytest.raises(HTTPException) as exc:
        app_module.prepare_generation(req)
    assert "请粘贴资讯内容" in exc.value.detail


def test_prepare_generation_valid_returns_prompts():
    req = app_module.GenerateRequest(
        api_key="k",
        intent="2",
        data={"name": "某工具"},
        platforms=["小红书"],
        length_desc="约100字",
    )
    platforms, system_prompt, user_prompt = app_module.prepare_generation(req)
    assert platforms == ["小红书"]
    assert "小红书" in system_prompt
    assert "约100字" in system_prompt
    assert "某工具" in user_prompt


def test_prepare_generation_search_failure_degrades(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("tavily down")

    monkeypatch.setattr(app_module, "search_tavily", boom)
    req = app_module.GenerateRequest(
        api_key="k",
        intent="1",
        data={"title": "某新闻", "content": "新闻正文"},
        search_key="tvly-test",
    )
    platforms, _system_prompt, user_prompt = app_module.prepare_generation(req)
    assert len(platforms) == 4
    assert "新闻正文" in user_prompt


# ---------------------------------------------------------------------------
# API 接口
# ---------------------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "HISTORY_DB", str(tmp_path / "history.db"))
    monkeypatch.setattr(app_module, "KNOWLEDGE_BASE", [])
    with TestClient(app_module.app) as test_client:
        yield test_client


def test_generate_endpoint(client, monkeypatch):
    monkeypatch.setattr(
        app_module, "call_llm", lambda *args, **kwargs: {"小红书": "测试文案"}
    )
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
    monkeypatch.setattr(
        app_module, "call_llm", lambda *args, **kwargs: {"小红书": "测试文案"}
    )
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
    def fake_stream(*args, **kwargs):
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
    monkeypatch.setattr(
        app_module, "call_llm", lambda *args, **kwargs: {"小红书": "修改后文案"}
    )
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
    monkeypatch.setattr(
        app_module, "get_embedding", lambda api_key, text: [1.0, 0.0]
    )
    resp = client.post(
        "/api/rag/upload",
        json={"api_key": "k", "text": "abcdefghij"},
    )
    assert resp.status_code == 200
    assert resp.json()["chunks"] == 1
    assert client.get("/api/rag/status").json()["count"] == 1
    assert client.post("/api/rag/clear").json()["count"] == 0
