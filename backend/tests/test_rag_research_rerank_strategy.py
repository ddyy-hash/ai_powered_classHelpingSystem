import asyncio

from services.knowledge.rag import main as rag_main


def test_apply_rerank_strategy_uses_standard_reranker_for_fast_route(monkeypatch):
    called = {"standard": False, "research": False}

    async def fake_standard(query, documents, top_k=5):
        called["standard"] = True
        return documents[:top_k]

    async def fake_research(query, documents, top_k=5, has_image=False):
        called["research"] = True
        return documents[:top_k]

    monkeypatch.setattr("services.knowledge.rerank.main.rerank_documents", fake_standard)
    monkeypatch.setattr("services.knowledge.rerank.main.rerank_documents_research", fake_research)

    result = asyncio.run(
        rag_main.apply_rerank_strategy(
            query="什么是多态",
            documents=[{"doc_id": "1", "content": "x"}],
            top_k=1,
            research_route_name="fast",
            has_image=False,
        )
    )

    assert called["standard"] is True
    assert called["research"] is False
    assert result


def test_apply_rerank_strategy_uses_research_reranker_for_precise_route(monkeypatch):
    called = {"standard": False, "research": False}

    async def fake_standard(query, documents, top_k=5):
        called["standard"] = True
        return documents[:top_k]

    async def fake_research(query, documents, top_k=5, has_image=False):
        called["research"] = True
        return documents[:top_k]

    monkeypatch.setattr("services.knowledge.rerank.main.rerank_documents", fake_standard)
    monkeypatch.setattr("services.knowledge.rerank.main.rerank_documents_research", fake_research)

    result = asyncio.run(
        rag_main.apply_rerank_strategy(
            query="Java 继承和组合的区别是什么？",
            documents=[{"doc_id": "1", "content": "x"}],
            top_k=1,
            research_route_name="precise",
            has_image=False,
        )
    )

    assert called["standard"] is False
    assert called["research"] is True
    assert result
