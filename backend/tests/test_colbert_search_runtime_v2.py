from services.knowledge.colbert.main import search_colbert_candidates


def test_search_colbert_candidates_returns_ranked_results():
    results = search_colbert_candidates(
        query="Java 继承和组合的区别",
        candidates=[
            {
                "doc_id": "doc-1",
                "chunk_id": "chunk-1",
                "content": "Java 中继承表示 is-a，组合表示 has-a，组合通常耦合更低。",
                "source": "oop-notes",
            },
            {
                "doc_id": "doc-2",
                "chunk_id": "chunk-2",
                "content": "循环语句包括 for 和 while。",
                "source": "syntax-notes",
            },
        ],
        top_k=2,
    )

    assert len(results) == 2
    assert results[0]["doc_id"] == "doc-1"
    assert results[0]["retrieval_stage"] == "colbert"
    assert results[0]["score"] >= results[1]["score"]

