import os
import re

from fastapi.testclient import TestClient
import httpx
from openai import APITimeoutError
import pytest

import api


@pytest.mark.parametrize("payload", [{}, {"question": "  "}, {"question": "问" * 1001}])
def test_chat_validates_question(payload):
    with TestClient(api.app) as client:
        assert client.post("/chat", json=payload).status_code == 422


def test_chat_public_response_excludes_internal_evidence(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "offline-key")
    monkeypatch.setattr(api, "load_dotenv", lambda *_: None)
    monkeypatch.setattr(api, "run_agent", lambda *_: {
        "answer": "E17 发生 3 次故障 [K1-1]。",
        "sources": [{"reference": "K1-1", "source": "e17.md", "section": "异常", "text": "内部片段"}],
        "tool_calls": [{"result": {"sql": "internal SQL"}}],
    })
    with TestClient(api.app) as client:
        response = client.post("/chat", json={"question": "E17"})
    assert response.status_code == 200
    assert response.json() == {
        "answer": "E17 发生 3 次故障 [K1-1]。",
        "sources": [{"reference": "K1-1", "source": "e17.md", "section": "异常"}],
    }


def test_chat_without_key(monkeypatch):
    monkeypatch.setattr(api, "load_dotenv", lambda *_: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with TestClient(api.app) as client:
        assert client.post("/chat", json={"question": "E17"}).status_code == 503


def test_chat_maps_upstream_timeout(monkeypatch):
    monkeypatch.setattr(api, "load_dotenv", lambda *_: None)
    monkeypatch.setenv("GEMINI_API_KEY", "offline-key")

    def timeout(*_):
        raise APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))

    monkeypatch.setattr(api, "run_agent", timeout)
    with TestClient(api.app) as client:
        assert client.post("/chat", json={"question": "E17"}).status_code == 504


def test_home_and_supporting_pages():
    with TestClient(api.app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "text/html" in home.headers["content-type"]
        assert 'href="/playground"' in home.text
        assert client.get("/playground").status_code == 200
        assert client.get("/docs").status_code == 200


def test_chat_can_be_resubmitted_after_upstream_timeout(monkeypatch):
    monkeypatch.setattr(api, "load_dotenv", lambda *_: None)
    monkeypatch.setenv("GEMINI_API_KEY", "offline-key")
    question = "E17 在 2026 年 11 月发生了几次故障？"
    submitted = []

    def run_agent(_client, _model, question):
        submitted.append(question)
        if len(submitted) == 1:
            raise APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))
        return {"answer": "按故障发生时间统计，共 3 次。", "sources": []}

    monkeypatch.setattr(api, "run_agent", run_agent)
    with TestClient(api.app) as client:
        assert client.post("/chat", json={"question": question}).status_code == 504
        retry = client.post("/chat", json={"question": question})
    assert retry.status_code == 200
    assert retry.json()["answer"] == "按故障发生时间统计，共 3 次。"
    assert submitted == [question, question]


@pytest.mark.skipif(os.getenv("RUN_GEMINI_TESTS") != "1", reason="opt-in real Gemini request")
def test_live_gemini_mixed_chat():
    with TestClient(api.app) as client:
        response = client.post("/chat", json={
            "question": "E17 在 2026 年 11 月坏了几次？异常振动时应该记录什么？",
        })
    assert response.status_code == 200, response.text
    result = response.json()
    assert re.search(r"(?:3|三)\s*次", result["answer"])
    assert "时间" in result["answer"] and "现象" in result["answer"]
    assert any(source["source"] == "e17-maintenance.md" for source in result["sources"])
