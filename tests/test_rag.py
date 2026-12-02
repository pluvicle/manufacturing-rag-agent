from array import array
from unittest.mock import Mock

from documents import load_chunks
import retrieve


def test_chunks_preserve_source_section_and_length(tmp_path):
    (tmp_path / "equipment.md").write_text("## 维护\n甲乙丙丁戊己\n\n## 点检\n检查设备", encoding="utf-8")
    chunks = load_chunks(tmp_path, limit=4)
    assert [(c.source, c.section, c.number, c.text) for c in chunks] == [
        ("equipment.md", "维护", 1, "甲乙丙丁"),
        ("equipment.md", "维护", 2, "戊己"),
        ("equipment.md", "点检", 3, "检查设备"),
    ]


def test_persistent_index_reuses_vectors_and_refreshes_on_edit(tmp_path, monkeypatch):
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    document = knowledge / "test.md"
    document.write_text("## 点检\n每周检查一次。", encoding="utf-8")
    monkeypatch.setattr(retrieve, "KNOWLEDGE_DIR", knowledge)
    monkeypatch.setattr(retrieve, "INDEX_DIR", tmp_path / "index")

    # Keep the real Chroma index and replace only embedding inference.
    model = Mock()
    model.passage_embed.side_effect = lambda texts: [array("f", [1, 0]) for _ in texts]
    model.query_embed.return_value = [array("f", [1, 0])]
    monkeypatch.setattr(retrieve, "TextEmbedding", Mock(return_value=model))

    assert retrieve.search("点检", 1)[0][1] == "每周检查一次。"
    assert retrieve.search("点检", 1)[0][1] == "每周检查一次。"
    model.passage_embed.assert_called_once()
    assert (retrieve.INDEX_DIR / "chroma.sqlite3").is_file()

    document.write_text("## 点检\n每天检查一次。", encoding="utf-8")
    assert retrieve.search("点检", 1)[0][1] == "每天检查一次。"
    assert model.passage_embed.call_count == 2


def test_reranking_sorts_and_retains_source(monkeypatch):
    first = ({"source": "first.md"}, "第一段")
    second = ({"source": "second.md"}, "第二段")
    search = Mock(return_value=[first, second])
    reranker = Mock()
    reranker.rerank.return_value = iter([0.1, 0.9])
    monkeypatch.setattr(retrieve, "search", search)
    monkeypatch.setattr(retrieve, "TextCrossEncoder", Mock(return_value=reranker))

    assert retrieve.search_reranked("怎么点检", 1) == [second]
    search.assert_called_once_with("怎么点检", top_k=10)
    reranker.rerank.assert_called_once_with("怎么点检", ["第一段", "第二段"])
