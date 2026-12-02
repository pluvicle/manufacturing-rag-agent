from types import SimpleNamespace
from unittest.mock import Mock

import ask_agent


def response(content=None, names=()):
    calls = [
        SimpleNamespace(
            type="function", id=f"call-{index}",
            function=SimpleNamespace(name=name, arguments='{"question":"E17"}'),
        )
        for index, name in enumerate(names, start=1)
    ]
    message = SimpleNamespace(tool_calls=calls, content=content, model_dump=lambda **_: {"role": "assistant"})
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_agent_routes_mixed_question_and_returns_document_source(monkeypatch):
    sql_tool = Mock(return_value={"status": "ok", "rows": [[3]]})
    rag_tool = Mock(return_value=[({"source": "e17.md", "section": "异常"}, "记录时间。")])
    monkeypatch.setattr(ask_agent, "answer_question", sql_tool)
    monkeypatch.setattr(ask_agent, "search_reranked", rag_tool)
    client = Mock()
    client.chat.completions.create.side_effect = [
        response(names=("query_database", "search_knowledge")),
        response(content="发生 3 次，记下时间 [K2-1]。"),
    ]

    result = ask_agent.run_agent(client, "offline", "故障次数和处理方法？")
    assert [call["tool"] for call in result["tool_calls"]] == ["query_database", "search_knowledge"]
    assert result["sources"][0]["source"] == "e17.md"
    sql_tool.assert_called_once_with(client, "offline", "E17", explain=False)
    rag_tool.assert_called_once_with("E17", top_k=3)


def test_agent_enforces_tool_limit(monkeypatch):
    dispatch = Mock(return_value={"status": "ok"})
    monkeypatch.setattr(ask_agent, "dispatch", dispatch)
    client = Mock()
    client.chat.completions.create.side_effect = [
        response(names=("query_database",) * (ask_agent.MAX_TOOL_CALLS + 1)),
        response(content="已汇总"),
    ]

    result = ask_agent.run_agent(client, "offline", "查一下数据")
    assert len(result["tool_calls"]) == dispatch.call_count == ask_agent.MAX_TOOL_CALLS
    final = client.chat.completions.create.call_args.kwargs
    assert final["tool_choice"] == "none"
    assert "上限" in final["messages"][-1]["content"]


def test_agent_rejects_unknown_tool_and_blank_question():
    assert ask_agent.dispatch(None, "offline", "unknown", "{}", 1)["status"] == "tool_error"
    assert ask_agent.dispatch(None, "offline", "query_database", '{"question":" "}', 1)["status"] == "tool_error"
